"""The "Color palette" dialog and what the window does with it: one color for another everywhere,
the colorings of the template, one undo step, and the places of the window that offer it.
"""

from __future__ import annotations

import weakref
from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QToolButton,
)

from bdstyler import i18n
from bdstyler.core.palette import apply_changes, color_uses, palette_of
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.templates import get_template, infer_coloring
from bdstyler.gui import painting
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.palette_dialog import PaletteDialog, describe_color
from bdstyler.gui.template_gallery import VARIANT_SIZE
from bdstyler.models import Menu, Project


def painted(project: Project) -> list[tuple[str, str]]:
    return [(use.kind, use.color) for use in color_uses(project)]


def series(variant: str = "teal") -> Project:
    return get_template("series").build(variant)


def without_popups(project: Project) -> Project:
    """``project`` with its menu alone: the titles of a template have pop-up menus."""
    for title in project.titles:
        title.popup = None
    return project


def dialog_for(project: Project) -> PaletteDialog:
    coloring = project.coloring or infer_coloring(project)
    return PaletteDialog(project, coloring=coloring)


def picking(color: str | None) -> Callable[[str], str | None]:
    return lambda _rgb: color


@pytest.fixture
def window(qapp: QApplication) -> Iterator[MainWindow]:
    win = MainWindow(ProjectDocument(series()), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
    win.show()
    qapp.processEvents()
    yield win
    win.close()


class TestDialog:
    def test_it_lists_the_colors_that_the_menus_show(self, qapp: QApplication) -> None:
        project = series()
        dialog = dialog_for(project)
        assert dialog.colors() == [color.rgb for color in palette_of(project)]
        first = palette_of(project)[0]
        button = dialog.color_buttons[first.rgb]
        assert button.text() == first.rgb
        assert describe_color(first) in button.accessibleName()
        assert not dialog.is_changed() and dialog.changes() == []

    def test_a_color_changes_everywhere_it_is_used(self, qapp: QApplication) -> None:
        project = series()
        dialog = dialog_for(project)
        first = dialog.colors()[0]
        dialog.pick_color = picking("#123456")
        dialog.color_buttons[first].click()
        assert "#123456" in dialog.colors() and first not in dialog.colors()
        changed = {use.color[:7] for use, _color in dialog.changes()}
        assert changed == {first}
        assert {color[:7] for _use, color in dialog.changes()} == {"#123456"}
        assert painted(project) == painted(series())  # the project itself is left alone

    def test_nothing_changes_without_another_color(self, qapp: QApplication) -> None:
        dialog = dialog_for(series())
        first = dialog.colors()[0]
        for answer in (None, first.lower()):
            dialog.pick_color = picking(answer)
            dialog.change_color(first)
            assert not dialog.is_changed()

    def test_it_offers_the_colorings_of_the_template(self, qapp: QApplication) -> None:
        project = series()
        dialog = dialog_for(project)
        template = get_template("series")
        assert dialog.variants.variant_keys() == [variant.key for variant in template.variants]
        assert dialog.variants.current_variant() == "teal"
        assert template.name in dialog.variants_label.text()

        dialog.variants.select_variant("amber")  # as a click does
        assert dialog.variants.current_variant() == "amber"
        apply_changes(project, dialog.changes())
        assert painted(project) == painted(series("amber"))

    def test_no_coloring_is_chosen_once_a_color_was_changed_by_hand(
        self, qapp: QApplication
    ) -> None:
        dialog = dialog_for(series())
        dialog.pick_color = picking("#123456")
        dialog.change_color(dialog.colors()[0])
        assert dialog.variants.current_variant() is None
        dialog.variants.select_variant("amber")
        assert dialog.variants.current_variant() == "amber"
        assert "#123456" not in dialog.colors()

    def test_reset_brings_back_the_colors_of_the_opening(self, qapp: QApplication) -> None:
        dialog = dialog_for(series())
        colors = dialog.colors()
        dialog.variants.select_variant("amber")
        dialog.pick_color = picking("#123456")
        dialog.change_color(dialog.colors()[0])
        dialog.reset_button.click()
        assert dialog.colors() == colors
        assert dialog.variants.current_variant() == "teal"
        assert not dialog.is_changed()

    def test_the_menu_previewed_is_chosen_in_a_list(self, qapp: QApplication) -> None:
        project = get_template("movie").build()  # two menus and the pop-up menu of the film
        dialog = dialog_for(project)
        assert not dialog.menu_combo.isHidden()
        assert [dialog.menu_combo.itemText(i) for i in range(dialog.menu_combo.count())] == [
            *(menu.name for menu in project.menus),
            "Menu pop-up de « Film »",
        ]
        before = dialog.preview.pixmap().toImage()
        dialog.menu_combo.setCurrentIndex(1)
        assert dialog.preview.pixmap().toImage() != before

    def test_a_wider_window_shows_the_menu_larger(self, qapp: QApplication) -> None:
        dialog = dialog_for(series())
        dialog.show()
        qapp.processEvents()
        size, hint = dialog.size(), dialog.sizeHint()
        before = dialog.preview.pixmap().deviceIndependentSize()
        assert before.width() >= 480
        dialog.resize(size.width() + 500, size.height() + 300)
        qapp.processEvents()
        after = dialog.preview.pixmap().deviceIndependentSize()
        assert after.width() > before.width() + 100
        assert abs(after.width() * 9 / 16 - after.height()) <= 1
        assert after.width() <= dialog.preview.width()
        assert after.height() <= dialog.preview.height()
        # the size of the picture does not count in that of the window: it can be made small again
        assert dialog.sizeHint() == hint
        dialog.resize(size)
        qapp.processEvents()
        assert dialog.size() == size
        assert dialog.preview.pixmap().deviceIndependentSize() == before
        dialog.close()

    def test_the_descriptions_of_the_colors_get_room_before_the_menu_takes_it(
        self, qapp: QApplication, on_screen: Callable[[QRect], None]
    ) -> None:
        """A window wider than its columns ask widens the descriptions first: they need no more
        than so much, and the menu takes the rest."""
        on_screen(QRect(0, 0, 1920, 1040))
        dialog = dialog_for(series())
        dialog.show()
        qapp.processEvents()
        colors = dialog.findChild(QScrollArea)
        assert colors is not None
        start = colors.width()
        dialog.resize(dialog.sizeHint().width() + 80, dialog.height())
        qapp.processEvents()
        assert colors.width() >= min(start + 40, 480)
        dialog.resize(dialog.width() + 600, dialog.height())
        qapp.processEvents()
        assert colors.width() == 480
        assert dialog.preview.width() > 700
        dialog.close()

    def test_without_a_known_template_only_the_colors_are_offered(self, qapp: QApplication) -> None:
        project = Project(menus=[Menu(name="Accueil")])
        dialog = dialog_for(project)
        assert dialog.variants.isHidden() and dialog.variants_label.isHidden()
        assert dialog.menu_combo.isHidden()  # a single menu
        assert dialog.colors() == [color.rgb for color in palette_of(project)]

    def test_the_colorings_of_a_template_unknown_here_are_offered(self, qapp: QApplication) -> None:
        # a project made with a template that a later version of BDStyler added
        project = series()
        coloring = infer_coloring(project)
        assert coloring is not None
        coloring.template = "from-a-later-version"
        project.coloring = coloring
        dialog = dialog_for(project)
        assert dialog.variants_label.text() == "Coloris"
        assert dialog.variants.variant_keys() == [v.key for v in get_template("series").variants]
        assert dialog.variants.item(0).text() == dialog.variants.variant_keys()[0]

    def test_long_descriptions_are_shown_whole(self, qapp: QApplication) -> None:
        previous = i18n.current_language()
        assert i18n.install("de") == "de"  # the longest ones
        try:
            dialog = dialog_for(get_template("travel").build())
        finally:
            i18n.install(previous)
        dialog.show()
        for width in (dialog.sizeHint().width(), dialog.minimumSizeHint().width()):
            dialog.resize(width, dialog.sizeHint().height())
            qapp.processEvents()
            labels = [
                label
                for label in dialog.color_buttons[dialog.colors()[0]].parent().findChildren(QLabel)
                if label.isVisible()
            ]
            assert len(labels) == len(dialog.colors())
            clipped = [
                label.text()
                for label in labels
                if label.height() < label.heightForWidth(label.width())
            ]
            assert clipped == []
        dialog.close()

    def test_the_list_of_the_colors_is_no_stop_of_the_tab_key(self, qapp: QApplication) -> None:
        """It took the focus without a sign of it; the colors in it are stops of their own."""
        dialog = dialog_for(series())
        dialog.show()
        dialog.activateWindow()
        qapp.processEvents()
        reached = set()
        for _ in range(2 * len(dialog.color_buttons) + 20):
            QTest.keyClick(qapp.focusWidget(), Qt.Key.Key_Tab)
            reached.add(qapp.focusWidget())
        assert set(dialog.color_buttons.values()) <= reached
        assert not [widget for widget in reached if isinstance(widget, QScrollArea)]
        dialog.close()

    def test_it_is_freed_as_soon_as_it_is_dropped(self, qapp: QApplication) -> None:
        # a dialog held by a cycle of references would die on whatever thread runs the collector
        dialog = dialog_for(series())
        reference = weakref.ref(dialog)
        del dialog
        assert reference() is None


class TestPopupMenus:
    """The pop-up menus of the titles have their colors too: they are among the menus previewed,
    under the names of their titles."""

    @pytest.fixture
    def project(self) -> Project:
        """A disc with one menu, whose first title has the standard pop-up menu."""
        project = without_popups(series())
        title = project.titles[0]
        title.name = "Le départ"
        title.popup = standard_popup(project, title)
        return project

    @staticmethod
    def pictures(dialog: PaletteDialog) -> list[QImage]:
        """The menu as each coloring of the template would make it."""
        return [
            dialog.variants.item(row).icon().pixmap(VARIANT_SIZE).toImage()
            for row in range(dialog.variants.count())
        ]

    def test_they_follow_the_menus_of_the_disc_in_the_list(
        self, qapp: QApplication, project: Project
    ) -> None:
        one = without_popups(series())
        assert dialog_for(one).menu_combo.isHidden()  # one menu: nothing to choose
        dialog = dialog_for(project)
        combo = dialog.menu_combo
        assert not combo.isHidden()
        assert [combo.itemText(i) for i in range(combo.count())] == [
            project.menus[0].name,
            "Menu pop-up de « Le départ »",
        ]
        before, colorings = dialog.preview.pixmap().toImage(), self.pictures(dialog)
        combo.setCurrentIndex(1)
        shown = dialog.preview.pixmap().toImage()
        assert shown != before and shown.pixelColor(2, 2) == QColor(painting._MOVIE_PLACE)
        others = self.pictures(dialog)
        assert len(others) == len(colorings) and all(
            one != other for one, other in zip(others, colorings, strict=True)
        )  # the colorings are those of the menu chosen
        assert dialog._project.top_menu_id == project.top_menu_id  # which is not the main menu

    def test_they_change_with_the_colors_of_the_disc(
        self, qapp: QApplication, project: Project
    ) -> None:
        title = project.titles[0]
        assert title.popup is not None
        dialog = dialog_for(project)
        dialog.menu_combo.setCurrentIndex(1)
        before = dialog.preview.pixmap().toImage()
        selected = title.popup.buttons()[0].style.selected.fill[:7]
        dialog.pick_color = picking("#123456")
        dialog.change_color(selected)
        assert dialog.preview.pixmap().toImage() != before
        changed = {use.menu_id for use, _color in dialog.changes()}
        assert title.popup.id in changed  # with whatever else had that color

    def test_a_long_name_does_not_widen_the_dialog(
        self, qapp: QApplication, project: Project
    ) -> None:
        usual = dialog_for(project).minimumSizeHint().width()
        project.titles[0].name = "Le grand départ, version intégrale non coupée " * 4
        assert dialog_for(project).minimumSizeHint().width() == usual

    def test_the_one_that_is_open_is_previewed(self, window: MainWindow, project: Project) -> None:
        window.set_document(ProjectDocument(project))
        title = project.titles[0]
        assert title.popup is not None
        window.edit_title_popup(title.id)
        dialog = window.edit_palette()
        assert dialog.menu_combo.currentData() == title.popup.id
        before = title.popup.buttons()[0].style.selected.fill
        dialog.variants.select_variant("amber")  # its buttons follow those of the main menu
        dialog.accept()
        assert title.popup.buttons()[0].style.selected.fill != before
        assert window.document.undo_stack.count() == 1
        window.act_undo.trigger()
        assert title.popup.buttons()[0].style.selected.fill == before


class TestWindow:
    def test_the_colors_change_in_one_undo_step(self, window: MainWindow) -> None:
        before = painted(window.document.project)
        assert window.act_palette.isEnabled()
        dialog = window.edit_palette()
        assert dialog.parent() is window and dialog.isVisible()
        dialog.variants.select_variant("amber")
        dialog.accept()
        assert painted(window.document.project) == painted(series("amber"))
        assert window.document.undo_stack.undoText() == "Changer les couleurs"

        window.act_undo.trigger()
        assert painted(window.document.project) == before
        assert not window.document.is_modified
        window.act_redo.trigger()
        assert painted(window.document.project) == painted(series("amber"))

    def test_the_coloring_is_recorded_with_the_project(self, window: MainWindow) -> None:
        dialog = window.edit_palette()
        dialog.variants.select_variant("amber")
        dialog.accept()
        coloring = window.document.project.coloring
        assert coloring is not None
        assert {slot.current for slot in coloring.slots} == {
            slot.colors[coloring.variants.index("amber")] for slot in coloring.slots
        }
        again = window.edit_palette()
        assert again.variants.current_variant() == "amber"
        again.reject()

    def test_a_project_made_before_colorings_gets_one(self, window: MainWindow) -> None:
        window.document.project.coloring = None  # as an earlier version saved it
        dialog = window.edit_palette()
        assert dialog.variants.current_variant() == "teal"
        dialog.accept()  # nothing changed: nothing recorded
        assert window.document.project.coloring is None
        assert window.document.undo_stack.count() == 0

        dialog = window.edit_palette()
        dialog.pick_color = picking("#123456")
        dialog.change_color(dialog.colors()[0])
        dialog.accept()
        coloring = window.document.project.coloring
        assert coloring is not None and coloring.template == "series"
        again = window.edit_palette()  # no longer guessed from the colors, but read
        assert again.variants.variant_keys() == coloring.variants
        again.reject()

    def test_cancel_leaves_the_project_alone(self, window: MainWindow) -> None:
        before = painted(window.document.project)
        dialog = window.edit_palette()
        dialog.variants.select_variant("amber")
        dialog.reject()
        assert painted(window.document.project) == before
        assert not window.document.is_modified

    def test_the_preview_shows_the_menu_that_is_open(self, window: MainWindow) -> None:
        window.set_document(ProjectDocument(get_template("movie").build()))
        other = window.document.project.menus[1]
        window.open_menu(other.id)
        dialog = window.edit_palette()
        assert dialog.menu_combo.currentData() == other.id
        dialog.reject()
        assert dialog.result() == QDialog.DialogCode.Rejected

    def test_the_palette_needs_a_menu_and_no_simulation(self, window: MainWindow) -> None:
        window.set_simulation(True)
        assert not window.act_palette.isEnabled()
        window.set_simulation(False)
        assert window.act_palette.isEnabled()
        window.set_document(ProjectDocument(Project(name="vide")))
        assert not window.act_palette.isEnabled()


class TestWithinReach:
    """The window has no menu bar on Windows and Linux: where the palette is offered."""

    def test_the_style_tab_of_the_inspector_offers_it(
        self, qapp: QApplication, window: MainWindow
    ) -> None:
        window._format_pane.tabs["style"].click()
        qapp.processEvents()
        (button,) = [
            b
            for b in window._props.findChildren(QPushButton)
            if b.text() == "Palette de couleurs…" and b.isVisible()
        ]
        swatches = [
            s for s in window._props.findChildren(QToolButton, "paletteSwatch") if s.isVisible()
        ]
        assert len(swatches) == len(palette_of(window.document.project))
        for widget in (button, swatches[0]):
            widget.click()
            (dialog,) = [d for d in window.findChildren(PaletteDialog) if d.isVisible()]
            dialog.reject()
            qapp.processEvents()

    def test_the_search_for_a_command_runs_it(self, qapp: QApplication, window: MainWindow) -> None:
        search = window._header.search
        assert "Palette de couleurs" in search.search("palette")
        search.run("Palette de couleurs")
        for _ in range(3):  # run once the list of the search is closed
            qapp.processEvents()
        (dialog,) = [d for d in window.findChildren(PaletteDialog) if d.isVisible()]
        dialog.reject()

    def test_the_menu_bar_of_macos_has_it_in_the_menu_menu(
        self, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(MainWindow, "_uses_system_menu_bar", lambda self: True)
        window = MainWindow(ProjectDocument(series()), restore_state=False)
        try:
            menus = [action.menu() for action in window.menuBar().actions()]
            found = [m for m in menus if m is not None and window.act_palette in m.actions()]
            assert [menu.title() for menu in found] == ["&Menu"]
        finally:
            window.close()
