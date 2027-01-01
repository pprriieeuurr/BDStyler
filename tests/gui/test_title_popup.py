"""The pop-up menu of a title in the window: the operations that make it, make it again and take it
away, what the document says of each one, the section of the "Title" panel with its place and its
width, the menu in the editor, the right-click menu and the row of its title, the command.

What the standard menu has: ``tests/core/test_standard_popup.py``; how the editor draws it:
``test_menu_scene.py``; its simulation: ``test_main_window.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage, QKeySequence, QPainter, QTextDocument
from PySide6.QtGui import Qt as RichText
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QStyleOptionViewItem,
)

from bdstyler import i18n
from bdstyler.core.settings import SettingsStore
from bdstyler.gui import main_window as main_window_module
from bdstyler.gui import operations as ops
from bdstyler.gui.design.tokens import current
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.properties_panel import ActionsEditor, ValueCombo
from bdstyler.gui.shell.inspector import PROPERTIES, STYLE, TITLE
from bdstyler.gui.shell.sidebar import _DETAIL, _title_detail
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import (
    ActionKind,
    BackgroundKind,
    Button,
    Chapter,
    ElementKind,
    Menu,
    MenuResolution,
    Project,
    TextElement,
    Title,
    VideoFormat,
)

if TYPE_CHECKING:
    from conftest import MenuSizeRow

MakePanel = Callable[..., TitlePanel]


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    return doc.project.titles[0]


@pytest.fixture
def panel(make_panel: MakePanel, doc: ProjectDocument) -> TitlePanel:
    """The panel of the film, wired to the changes of the project as the window wires it."""
    widget = make_panel()
    for signal in (doc.elementAdded, doc.elementRemoved, doc.elementChanged):
        signal.connect(widget.on_element_changed)
    return widget


def popup_of(title: Title) -> Menu:
    """The pop-up menu that the title must have."""
    assert title.popup is not None
    return title.popup


def close(color: QColor, wanted: QColor) -> bool:
    """Whether ``color`` is ``wanted``, but for what antialiasing takes from it."""
    pairs = zip(color.getRgb()[:3], wanted.getRgb()[:3], strict=True)
    return all(abs(one - other) <= 24 for one, other in pairs)


def labels(menu: Menu) -> list[str]:
    return [button.label for button in menu.buttons()]


class Heard:
    """What the document says, in its order: the signal and the identifier that it carries."""

    def __init__(self, doc: ProjectDocument) -> None:
        self.said: list[tuple[str, str]] = []
        doc.menuAdded.connect(self._menu_added)
        doc.menuRemoved.connect(self._menu_removed)
        doc.titleAdded.connect(self._title_added)
        doc.titleRemoved.connect(self._title_removed)
        doc.titleChanged.connect(self._title_changed)

    def take(self) -> list[tuple[str, str]]:
        """What was said since the last time."""
        said, self.said = self.said, []
        return said

    def _menu_added(self, identifier: str) -> None:
        self.said.append(("menu added", identifier))

    def _menu_removed(self, identifier: str) -> None:
        self.said.append(("menu removed", identifier))

    def _title_added(self, identifier: str) -> None:
        self.said.append(("title added", identifier))

    def _title_removed(self, identifier: str) -> None:
        self.said.append(("title removed", identifier))

    def _title_changed(self, identifier: str) -> None:
        self.said.append(("title changed", identifier))


# --------------------------------------------------------------------------- #
# Making it, making it again, taking it away
# --------------------------------------------------------------------------- #
class TestTheOperations:
    def test_it_is_made_from_the_title_in_one_undo_step(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        identifier = ops.add_popup(doc, film.id)
        popup = popup_of(film)
        assert popup.id == identifier and doc.project.popup_owner(identifier) is film
        # its two chapters, the other video, then the last row
        assert labels(popup) == ["1", "2", "Bonus", "Menu principal", "Depuis le début", "Fermer"]
        assert popup not in doc.project.menus
        assert doc.undo_stack.count() == 1
        assert doc.undo_stack.undoText() == "Créer le menu pop-up"
        doc.undo_stack.undo()
        assert film.popup is None
        doc.undo_stack.redo()
        assert film.popup is popup  # the same menu, which the steps after this one name

    def test_made_again_it_follows_the_title_and_the_first_one_comes_back_with_undo(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        ops.add_popup(doc, film.id)
        first = popup_of(film)
        first.buttons()[0].label = "Changé à la main"
        film.chapters.append(Chapter(time_ms=1_200_000, name="Fin"))
        identifier = ops.add_popup(doc, film.id)
        again = popup_of(film)
        assert again is not first and again.id == identifier != first.id
        assert labels(again)[:4] == ["1", "2", "3", "Bonus"]
        assert labels(again)[4:] == ["Menu principal", "Depuis le début", "Fermer"]
        assert doc.undo_stack.count() == 2
        assert doc.undo_stack.undoText() == "Refaire le menu pop-up"
        doc.undo_stack.undo()
        assert film.popup is first and labels(first)[0] == "Changé à la main"
        doc.undo_stack.redo()
        assert film.popup is again

    def test_it_is_taken_away_in_one_undo_step(self, doc: ProjectDocument, film: Title) -> None:
        ops.add_popup(doc, film.id)
        popup = popup_of(film)
        ops.remove_popup(doc, film.id)
        assert film.popup is None and doc.undo_stack.undoText() == "Retirer le menu pop-up"
        doc.undo_stack.undo()
        assert film.popup is popup
        doc.undo_stack.redo()
        assert film.popup is None

    def test_a_title_without_one_has_nothing_to_take_away(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        ops.remove_popup(doc, film.id)
        assert doc.undo_stack.count() == 0

    def test_removing_it_as_a_menu_takes_it_away_from_its_title(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        ops.add_popup(doc, film.id)
        menus = list(doc.project.menus)
        ops.delete_menu(doc, popup_of(film).id)
        assert film.popup is None and doc.project.menus == menus
        assert doc.undo_stack.undoText() == "Retirer le menu pop-up"

    def test_an_unknown_title_is_refused(self, doc: ProjectDocument) -> None:
        for operation in (ops.add_popup, ops.remove_popup):
            with pytest.raises(KeyError):
                operation(doc, "gone")
        assert doc.undo_stack.count() == 0

    def test_its_elements_change_like_those_of_any_menu(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        """Every step is undone and done again, the making of the menu included: the elements that
        they name are then still its own."""
        ops.add_popup(doc, film.id)
        popup = popup_of(film)
        close = popup.buttons()[-1]
        before = [element.id for element in popup.elements]
        left = close.rect.x
        ops.nudge_elements(doc, popup.id, [close.id], 12, 0)
        added = ops.new_element(ElementKind.TEXT, popup, (400, 300))
        ops.add_element(doc, popup.id, added)
        ops.delete_elements(doc, popup.id, [popup.buttons()[0].id])
        ops.set_default_button(doc, popup.id, close.id)
        after = [element.id for element in popup.elements]
        assert after == [*before[:2], *before[3:], added.id]  # without the first button
        steps = doc.undo_stack.count()
        while doc.undo_stack.canUndo():
            doc.undo_stack.undo()
        assert film.popup is None
        assert [element.id for element in popup.elements] == before and close.rect.x == left
        while doc.undo_stack.canRedo():
            doc.undo_stack.redo()
        assert doc.undo_stack.count() == steps and film.popup is popup
        assert [element.id for element in popup.elements] == after
        assert close.rect.x == left + 12 and popup.default_button_id == close.id


class TestWhatTheDocumentSays:
    def test_a_menu_is_removed_and_the_other_added_before_the_title_changes(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        heard = Heard(doc)
        first = ops.add_popup(doc, film.id)
        assert heard.take() == [("menu added", first), ("title changed", film.id)]
        second = ops.add_popup(doc, film.id)
        assert heard.take() == [
            ("menu removed", first),
            ("menu added", second),
            ("title changed", film.id),
        ]
        ops.remove_popup(doc, film.id)
        assert heard.take() == [("menu removed", second), ("title changed", film.id)]
        doc.undo_stack.undo()
        assert heard.take() == [("menu added", second), ("title changed", film.id)]

    def test_a_deleted_title_takes_its_menu_first_and_brings_it_back_without_a_word(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        """What shows the menu has left it before it hears that the title is gone; when the title
        comes back, an editor told of the menu would show it, which nobody asked for."""
        identifier = ops.add_popup(doc, film.id)
        popup = popup_of(film)
        heard = Heard(doc)
        ops.delete_title(doc, film.id)
        assert heard.take()[:2] == [("menu removed", identifier), ("title removed", film.id)]
        assert doc.project.find_menu(identifier) is None
        doc.undo_stack.undo()
        assert ("menu added", identifier) not in heard.take()
        assert doc.project.titles[0].popup is popup


# --------------------------------------------------------------------------- #
# The section of the panel
# --------------------------------------------------------------------------- #
def section_of(panel: TitlePanel) -> QGroupBox:
    group = panel.popup_button.parentWidget()
    assert isinstance(group, QGroupBox)
    return group


def buttons_shown(panel: TitlePanel) -> list[str]:
    """The buttons of the section that are there, from the top."""
    form = section_of(panel).layout()
    assert isinstance(form, QFormLayout)
    found = []
    for row in range(form.rowCount()):
        item = form.itemAt(row, QFormLayout.ItemRole.SpanningRole)
        widget = item.widget() if item is not None else None
        if isinstance(widget, QPushButton) and form.isRowVisible(row):
            found.append(widget.text())
    return found


class TestTheSection:
    def test_it_follows_the_playback(self, panel: TitlePanel) -> None:
        # the section of the photos is there for a slideshow only
        boxes = panel.findChildren(QGroupBox)
        sections = [box.title() for box in boxes if box.isVisibleTo(panel)]
        assert section_of(panel).title() == "Menu pop-up"
        assert sections[:4] == ["Titre", "Lecture", "Menu pop-up", "Chapitres (2)"]

    def test_without_one_it_says_what_the_key_does_and_offers_to_make_it(
        self, panel: TitlePanel
    ) -> None:
        assert panel.popup_label.text() == (
            "La touche Pop-up de la télécommande ne fait rien pendant ce titre."
        )
        assert buttons_shown(panel) == ["Créer le menu pop-up"]
        tip = panel.popup_button.toolTip()
        assert "menu standard" in tip and "pistes et des chapitres du titre" in tip

    def test_with_one_it_counts_its_buttons_and_offers_what_can_be_done(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.add_popup(doc, film.id)
        assert panel.popup_label.text() == (
            "6 boutons, que la touche Pop-up de la télécommande affiche sur le film."
        )
        assert buttons_shown(panel) == [
            "Modifier le menu pop-up",
            "Refaire le menu pop-up",
            "Retirer le menu pop-up",
        ]
        assert panel.popup_button.toolTip() == ""
        tip = panel.popup_again_button.toolTip()
        assert "changé à la main est perdu" in tip and "« Annuler »" in tip

    def test_only_the_buttons_that_show_count(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        """A hidden button is not on the disc, nor is a menu without any that shows."""
        ops.add_popup(doc, film.id)
        popup = popup_of(film)
        first, *others = popup.buttons()
        for button in others:
            doc.apply_element_field(popup.id, button.id, "visible", False)
        assert panel.popup_label.text() == (
            "1 bouton, que la touche Pop-up de la télécommande affiche sur le film."
        )
        doc.apply_element_field(popup.id, first.id, "visible", False)
        assert panel.popup_label.text() == (
            "Aucun bouton visible : ce menu ne sera pas sur le disque."
        )
        assert "Modifier le menu pop-up" in buttons_shown(panel)  # it is still there to change

    def test_it_says_that_few_players_have_tried_it(self, panel: TitlePanel) -> None:
        hint = section_of(panel).findChildren(QLabel)[-1]
        assert hint.text().startswith("Expérimental : essayé sur très peu de platines.")

    def test_it_is_the_menu_of_the_title_shown(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        bonus = doc.project.titles[1]
        ops.add_popup(doc, film.id)
        panel.set_context(doc, bonus.id)
        assert buttons_shown(panel) == ["Créer le menu pop-up"]
        panel.set_context(doc, film.id)
        assert buttons_shown(panel)[0] == "Modifier le menu pop-up"

    def test_it_follows_undo_and_redo(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.add_popup(doc, film.id)
        for _ in range(2):
            doc.undo_stack.undo()
            assert buttons_shown(panel) == ["Créer le menu pop-up"]
            doc.undo_stack.redo()
            assert buttons_shown(panel)[0] == "Modifier le menu pop-up"

    def test_its_buttons_ask_the_window_and_change_nothing_themselves(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        asked: list[tuple[str, str]] = []
        panel.popupRequested.connect(lambda title: asked.append(("open", title)))
        panel.popupAgainRequested.connect(lambda title: asked.append(("again", title)))
        panel.popupRemovalRequested.connect(lambda title: asked.append(("remove", title)))
        panel.popup_button.click()
        assert asked == [("open", film.id)] and doc.undo_stack.count() == 0
        ops.add_popup(doc, film.id)
        asked.clear()
        for button in (panel.popup_button, panel.popup_again_button, panel.popup_remove_button):
            button.click()
        assert asked == [("open", film.id), ("again", film.id), ("remove", film.id)]
        assert doc.undo_stack.count() == 1 and film.popup is not None

    def test_a_change_in_a_menu_leaves_the_rest_of_the_panel_as_it_is(
        self,
        panel: TitlePanel,
        doc: ProjectDocument,
        film: Title,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A drag changes an element at the rate of the mouse: the panel, behind the inspector,
        counts the buttons of the pop-up menu again and reads nothing else — and nothing at all
        for the other menus."""
        ops.add_popup(doc, film.id)
        popup = popup_of(film)
        reads: list[str] = []
        count = panel._show_popup
        monkeypatch.setattr(panel, "refresh", lambda: reads.append("the panel"))
        monkeypatch.setattr(
            panel, "_show_popup", lambda title: (reads.append("the section"), count(title))
        )
        ops.nudge_elements(doc, doc.project.menus[0].id, ["btn-play"], 5, 0)
        assert reads == []
        ops.delete_elements(doc, popup.id, [popup.buttons()[0].id])
        assert set(reads) == {"the section"}
        assert panel.popup_label.text().startswith("5 boutons")

    @pytest.mark.parametrize("name", i18n.available_languages())
    def test_nothing_of_it_is_cut_in_the_narrowest_panel(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title, language: None, name: str
    ) -> None:
        """The panel has no room to spare (310 px), whatever the language: its buttons are whole,
        its lines go on under one another, and it does not scroll sideways for them."""
        assert i18n.install(name) == name
        ops.add_popup(doc, film.id)
        panel = make_panel(shown=False)
        panel.resize(panel.minimumWidth(), 1600)
        panel.show()
        QApplication.processEvents()
        group = section_of(panel)
        assert group.minimumSizeHint().width() <= panel.viewport().width()
        for button in (panel.popup_button, panel.popup_again_button, panel.popup_remove_button):
            assert button.isVisible() and button.width() >= button.minimumSizeHint().width()
            assert group.rect().contains(button.geometry())
        for label in group.findChildren(QLabel):
            assert label.wordWrap() and label.height() >= label.heightForWidth(label.width())


# --------------------------------------------------------------------------- #
# The menu in the editor
# --------------------------------------------------------------------------- #
@pytest.fixture
def window(qapp: QApplication, sample_project: Project, tmp_path: Path) -> MainWindow:
    """The window, shown on the sample."""
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    win = MainWindow(ProjectDocument(sample_project), restore_state=False, settings=store)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    qapp.processEvents()
    return win


class Asked:
    """The questions of the window, answered by :attr:`answer`."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.answer = QMessageBox.StandardButton.Yes
        self.questions: list[tuple[str, str]] = []
        monkeypatch.setattr(main_window_module.QMessageBox, "question", self._question)

    def _question(
        self, _parent: object, heading: str, text: str, *_buttons: object
    ) -> QMessageBox.StandardButton:
        self.questions.append((heading, text))
        return self.answer


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> Asked:
    return Asked(monkeypatch)


def on_the_canvas(window: MainWindow) -> str:
    """The identifier of the menu that the editor shows."""
    scene = window.current_scene()
    return scene.menu_id if scene is not None else ""


class TestTheWindow:
    def test_a_name_is_typed_while_its_buttons_of_a_pop_up_menu_are_selected(
        self, window: MainWindow
    ) -> None:
        film, bonus = window.document.project.titles
        window.show_title(film.id)
        window._title_panel.popup_button.click()  # the menu, made and shown
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids([button.id for button in popup_of(film).buttons()])
        window.show_title(bonus.id)
        name = window._title_panel.name_edit
        name.selectAll()
        QTest.keyClicks(name, "Making")
        assert bonus.name == "Making" and window._format_pane.current == TITLE

    def test_it_is_made_from_the_panel_and_shown_with_its_properties(
        self, window: MainWindow
    ) -> None:
        film = window.document.project.titles[0]
        window.show_title(film.id)
        assert window._format_pane.current == TITLE
        window._title_panel.popup_button.click()
        popup = popup_of(film)
        assert on_the_canvas(window) == popup.id
        assert window._format_pane.current == PROPERTIES
        assert window._menu_label.text() == "Menu pop-up de « Film »"
        assert window._navigation.menu_list.current_id() == ""  # no thumbnail is its own
        assert not window._navigation.menu_list.selectedItems()
        assert window._navigation.video_list.current_id() == film.id
        assert window._navigation.layers_label.text() == f"CALQUES ({len(popup.elements)})"
        assert not window._navigation.background_row.isVisible()  # the movie is behind it

    def test_a_menu_of_the_disc_is_shown_again_with_its_thumbnail(self, window: MainWindow) -> None:
        film, main = window.document.project.titles[0], window.document.project.menus[0]
        window.edit_title_popup(film.id)
        window.open_menu(main.id)
        assert window._menu_label.text() == "Menu 1 sur 2"
        assert window._navigation.menu_list.current_id() == main.id
        assert window._navigation.background_row.isVisible()
        assert window.act_bg_color.isEnabled() and window.act_rename_menu.isEnabled()

    def test_it_is_opened_again_as_it_was_left(self, window: MainWindow) -> None:
        doc = window.document
        film = doc.project.titles[0]
        window.edit_title_popup(film.id)
        popup, view = popup_of(film), window.current_view()
        assert view is not None
        view.set_zoom(0.8)
        window.open_menu(doc.project.menus[0].id)
        steps = doc.undo_stack.count()
        window.show_title(film.id)
        window._title_panel.popup_button.click()  # "Modifier": it has one now
        assert window.current_view() is view and view.zoom == pytest.approx(0.8)
        assert film.popup is popup and doc.undo_stack.count() == steps
        assert window._format_pane.current == PROPERTIES

    def test_made_again_the_new_one_is_shown_in_place_of_the_other(
        self, window: MainWindow
    ) -> None:
        doc = window.document
        film = doc.project.titles[0]
        window.edit_title_popup(film.id)
        first = popup_of(film)
        window.show_title(film.id)
        window._title_panel.popup_again_button.click()
        again = popup_of(film)
        assert again is not first and on_the_canvas(window) == again.id
        assert first.id not in window._views and window._format_pane.current == PROPERTIES
        window.act_undo.trigger()
        assert film.popup is first and on_the_canvas(window) == first.id
        assert again.id not in window._views
        window.act_redo.trigger()
        assert film.popup is again and on_the_canvas(window) == again.id

    def test_undoing_its_making_shows_a_menu_of_the_disc(self, window: MainWindow) -> None:
        film, main = window.document.project.titles[0], window.document.project.menus[0]
        window.edit_title_popup(film.id)
        identifier = popup_of(film).id
        window.act_undo.trigger()
        assert film.popup is None and on_the_canvas(window) == main.id
        assert window._navigation.menu_list.current_id() == main.id
        assert identifier not in window._views and identifier not in window._scenes
        window.act_redo.trigger()
        assert on_the_canvas(window) == identifier

    def test_it_is_taken_away_once_confirmed(self, window: MainWindow, asked: Asked) -> None:
        film = window.document.project.titles[0]
        window.edit_title_popup(film.id)
        popup = popup_of(film)
        window.show_title(film.id)
        asked.answer = QMessageBox.StandardButton.No
        window._title_panel.popup_remove_button.click()
        count = len(popup.elements)
        assert asked.questions == [
            (
                "Retirer le menu pop-up",
                f"Retirer le menu pop-up de « Film » et ses {count} éléments ?\n"
                "Cette action est annulable.",
            )
        ]
        assert film.popup is popup and on_the_canvas(window) == popup.id
        asked.answer = QMessageBox.StandardButton.Yes
        window._title_panel.popup_remove_button.click()
        assert film.popup is None and popup.id not in window._views
        assert on_the_canvas(window) == window.document.project.menus[0].id
        assert window._title_panel.popup_button.text() == "Créer le menu pop-up"
        window.act_undo.trigger()
        assert film.popup is popup and on_the_canvas(window) == popup.id

    def test_removing_the_menu_shown_takes_it_away_from_its_title(
        self, window: MainWindow, asked: Asked
    ) -> None:
        film = window.document.project.titles[0]
        window.edit_title_popup(film.id)
        assert window.act_delete_menu.isEnabled()
        window.act_delete_menu.trigger()
        assert [heading for heading, _ in asked.questions] == ["Retirer le menu pop-up"]
        assert film.popup is None and len(window.document.project.menus) == 2

    def test_an_empty_one_is_taken_away_without_a_question(
        self, window: MainWindow, asked: Asked
    ) -> None:
        film = window.document.project.titles[0]
        window.edit_title_popup(film.id)
        popup_of(film).elements.clear()
        window.act_delete_menu.trigger()
        assert asked.questions == [] and film.popup is None

    def test_a_title_deleted_with_its_menu_on_the_canvas(self, window: MainWindow) -> None:
        doc = window.document
        film, main = doc.project.titles[0], doc.project.menus[0]
        window.edit_title_popup(film.id)
        popup = popup_of(film)
        ops.delete_title(doc, film.id)
        assert on_the_canvas(window) == main.id and popup.id not in window._views
        assert window._title_panel.title_id is None
        doc.undo_stack.undo()
        assert doc.project.titles[0].popup is popup
        assert on_the_canvas(window) == main.id  # the title is back, the canvas stays
        window.edit_title_popup(film.id)
        assert on_the_canvas(window) == popup.id

    @pytest.mark.parametrize("way", ["the panel", "undo", "its menu", "its title"])
    def test_that_of_another_title_does_not_take_its_place(
        self, window: MainWindow, asked: Asked, way: str
    ) -> None:
        """Both were opened. The tabs would show the one that is left, and its title would come with
        it to the panel: the next change would be made to a title that nobody chose."""
        doc = window.document
        film, bonus = doc.project.titles
        window.edit_title_popup(bonus.id)
        window.edit_title_popup(film.id)
        window.show_title(film.id)
        if way == "the panel":
            window._title_panel.popup_remove_button.click()
        elif way == "undo":
            window.act_undo.trigger()
        elif way == "its menu":
            window.act_delete_menu.trigger()
        else:
            ops.delete_title(doc, film.id)
        assert on_the_canvas(window) == doc.project.menus[0].id
        left = None if way == "its title" else film.id
        assert window._title_panel.title_id == left
        assert window._navigation.video_list.current_id() == (left or "")
        assert bonus.popup is not None and bonus.popup.id in window._views  # still open behind

    @pytest.mark.parametrize("place", ["before", "after", "none"])
    def test_a_menu_of_the_disc_that_goes_away_leaves_its_place_to_another_one(
        self, window: MainWindow, place: str
    ) -> None:
        """Whatever was opened next to it: the next menu of the disc that is open, else the main
        one."""
        doc = window.document
        film, bonus = doc.project.titles
        main, second = (menu.id for menu in doc.project.menus)
        third = ops.add_menu(doc)
        for identifier in list(window._views):
            window._close_view(identifier)
        window.edit_title_popup(film.id)
        for identifier in {"before": [second, third], "after": [third, second]}.get(place, [third]):
            window.open_menu(identifier)
            window.edit_title_popup(film.id if identifier == third else bonus.id)
        window.open_menu(third)
        window.show_title(bonus.id)
        ops.delete_menu(doc, third)
        assert on_the_canvas(window) == (main if place == "none" else second)
        assert window._title_panel.title_id == bonus.id

    def test_without_a_menu_of_the_disc_the_canvas_has_nothing_to_show(
        self, window: MainWindow
    ) -> None:
        doc = window.document
        film, bonus = doc.project.titles
        window.edit_title_popup(bonus.id)
        window.edit_title_popup(film.id)
        for menu in list(doc.project.menus):
            ops.delete_menu(doc, menu.id)
        assert on_the_canvas(window) == popup_of(film).id  # it stays, and so does its title
        window.show_title(film.id)
        window._title_panel.popup_again_button.click()
        assert on_the_canvas(window) == popup_of(film).id
        ops.remove_popup(doc, film.id)
        assert window.current_view() is None and window._views == {}
        assert window._canvas.currentWidget() is window._empty_canvas
        assert window._title_panel.title_id == film.id
        window.edit_title_popup(bonus.id)
        assert on_the_canvas(window) == popup_of(bonus).id

    def test_the_keyboard_that_comes_to_the_list_of_the_menus_changes_nothing(
        self, window: MainWindow, asked: Asked
    ) -> None:
        """No thumbnail is current during a pop-up menu: Qt would choose the first one as the Tab
        key reaches the list, and the list would open it."""
        film, main = window.document.project.titles[0], window.document.project.menus[0]
        window.edit_title_popup(film.id)
        menus = window._navigation.menu_list
        menus.setFocus(Qt.FocusReason.TabFocusReason)
        assert menus.hasFocus() and menus.current_id() == ""
        assert on_the_canvas(window) == popup_of(film).id
        edge = QPoint(menus.viewport().width() // 2, 0)  # of the frame around the list
        accent = QColor(current().accent)
        framed = menus.viewport().grab().toImage().pixelColor(edge)
        assert close(framed, accent)  # where the keyboard is, as no thumbnail says it
        QTest.keyClick(menus, Qt.Key.Key_Delete)
        assert asked.questions == [] and len(window.document.project.menus) == 2
        QTest.keyClick(menus, Qt.Key.Key_Right)  # an arrow chooses one
        assert on_the_canvas(window) == menus.current_id() != ""
        assert menus.current_id() in {menu.id for menu in window.document.project.menus}
        assert not close(menus.viewport().grab().toImage().pixelColor(edge), accent)
        window.open_menu(main.id)
        window._title_panel.setFocus()
        menus.setFocus(Qt.FocusReason.TabFocusReason)
        assert menus.current_id() == main.id  # with a menu of the disc, it is the one shown

    def test_the_keyboard_that_comes_to_the_list_of_the_titles_chooses_one(
        self, window: MainWindow
    ) -> None:
        """As before the pop-up menus: its rows show themselves in the inspector, no more."""
        titles = window._navigation.video_list
        titles.setCurrentRow(-1)
        titles.setFocus(Qt.FocusReason.TabFocusReason)
        assert titles.current_id() == window.document.project.titles[0].id

    def test_a_name_that_looks_like_html_is_read_as_it_is(
        self, window: MainWindow, asked: Asked
    ) -> None:
        """A tooltip and a message box guess whether their text is rich text: the name of the title
        was in bold, its marks gone."""
        doc = window.document
        film = doc.project.titles[0]
        film.name = "<b>Le grand départ</b>, version intégrale non coupée et remasterisée " * 3
        doc.titleChanged.emit(film.id)
        window.edit_title_popup(film.id)
        QApplication.processEvents()

        def read(text: str) -> str:
            assert RichText.mightBeRichText(text)
            page = QTextDocument()
            page.setHtml(text)
            return page.toPlainText()

        assert film.name.strip() in read(window._menu_label.toolTip())
        window.delete_menu(popup_of(film).id)
        ((heading, question),) = asked.questions
        assert heading == "Retirer le menu pop-up"
        assert f"Retirer le menu pop-up de « {film.name.strip()}" in read(question)

    def test_it_has_the_name_of_its_title(self, window: MainWindow) -> None:
        doc = window.document
        film = doc.project.titles[0]
        window.edit_title_popup(film.id)
        tab = window._tabs.currentIndex()
        assert window._tabs.tabText(tab) == "Menu pop-up de « Film »"
        field = window._title_panel.name_edit
        field.setText("Le film & la mer")
        field.textEdited.emit("Le film & la mer")
        assert film.name == "Le film & la mer"
        assert window._menu_label.text() == "Menu pop-up de « Le film & la mer »"
        assert window._tabs.tabText(tab) == "Menu pop-up de « Le film && la mer »"
        doc.undo_stack.undo()
        assert window._menu_label.text() == "Menu pop-up de « Film »"

    def test_a_long_name_does_not_widen_the_window(self, window: MainWindow) -> None:
        film = window.document.project.titles[0]
        window.edit_title_popup(film.id)
        QApplication.processEvents()
        before = window.minimumSizeHint().width()
        film.name = "Le grand départ, version intégrale non coupée et remasterisée " * 3
        window.document.titleChanged.emit(film.id)
        QApplication.processEvents()
        assert window.minimumSizeHint().width() <= before
        label = window._menu_label
        assert film.name in label.text()
        assert film.name in label.toolTip()  # where it is cut, the pointer gives it whole
        window.resize(1900, 850)
        QApplication.processEvents()
        assert label.width() < window._hint_label.width()  # what to do next is still read

    def test_what_makes_no_sense_for_it_is_out_of_reach(self, window: MainWindow) -> None:
        """Its background is the movie, its name that of its title, and it is never the main menu
        of the disc."""
        doc = window.document
        film, main = doc.project.titles[0], doc.project.menus[0]
        window.edit_title_popup(film.id)
        steps = doc.undo_stack.count()
        refused = (
            window.act_bg_color,
            window.act_bg_image,
            window.act_rename_menu,
            window.act_set_main,
            window.act_duplicate_menu,  # one per title, and no place among the menus of the disc
            window.act_menu_up,
            window.act_menu_down,
        )
        assert not any(action.isEnabled() for action in refused)
        offered = (window.act_add_text, window.act_add_button, window.act_delete_menu)
        assert all(action.isEnabled() for action in offered)
        window.choose_background_color()  # and, asked otherwise, nothing opens nor changes
        window.choose_background_image()
        window.set_background(color="#112233")
        window.rename_menu()
        window.duplicate_menu()
        window.move_menu_by(None, 1)
        window.set_main_menu(popup_of(film).id)
        assert doc.undo_stack.count() == steps and doc.project.top_menu_id == main.id
        assert popup_of(film).background.kind is BackgroundKind.COLOR

    def test_its_elements_are_edited_as_those_of_any_menu(self, window: MainWindow) -> None:
        doc = window.document
        film = doc.project.titles[0]
        window.edit_title_popup(film.id)
        popup, scene = popup_of(film), window.current_scene()
        assert scene is not None
        window.act_add_text.trigger()
        added = popup.elements[-1]
        assert isinstance(added, TextElement) and scene.selected_ids() == [added.id]
        scene.select_ids([popup.buttons()[-1].id])
        window._props.focus_primary_field()  # the text of the button, as a double-click does
        field = QApplication.focusWidget()
        assert isinstance(field, QLineEdit) and field.text() == "Fermer"
        field.setText("Retour au film")
        field.textEdited.emit("Retour au film")
        assert labels(popup)[-1] == "Retour au film"
        window.act_delete.trigger()
        kept = ["1", "2", "Bonus", "Menu principal", "Depuis le début"]
        assert labels(popup) == kept
        assert window._title_panel.popup_label.text().startswith("5 boutons")
        for _ in range(3):
            window.act_undo.trigger()
        assert labels(popup) == [*kept, "Fermer"]

    def test_the_selection_of_its_canvas_keeps_the_tab_of_the_inspector(
        self, window: MainWindow
    ) -> None:
        film = window.document.project.titles[0]
        window.edit_title_popup(film.id)
        window._format_pane.tabs[STYLE].click()
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids([popup_of(film).buttons()[0].id])
        assert window._format_pane.current == STYLE
        assert window._navigation.video_list.current_id() == film.id

    def test_the_commands_of_the_titles_act_on_the_title_of_the_menu_shown(
        self, window: MainWindow
    ) -> None:
        """The row of its title is the one that is chosen in the list: the panel, behind the
        inspector, is on that title too."""
        film, bonus = window.document.project.titles
        window.edit_title_popup(film.id)
        window.show_title(bonus.id)
        window.open_menu(popup_of(film).id)
        assert window._navigation.video_list.current_id() == film.id
        assert window._title_panel.title_id == film.id
        assert window._format_pane.current == TITLE  # the inspector stays where it was
        assert window.act_title_popup.text() == "Modifier le menu pop-up"

    def test_a_title_without_analysis_has_one_too(self, window: MainWindow) -> None:
        bonus = window.document.project.titles[1]
        window.edit_title_popup(bonus.id)
        popup = popup_of(bonus)
        assert labels(popup) == ["Film", "Menu principal", "Depuis le début", "Fermer"]
        kinds = [[action.kind for action in button.actions] for button in popup.buttons()]
        jump = ActionKind.JUMP_TITLE
        assert kinds == [[jump], [ActionKind.JUMP_MENU], [jump], []]

    def test_an_identifier_that_is_gone_does_nothing(self, window: MainWindow) -> None:
        for ask in (window.edit_title_popup, window.make_title_popup, window.remove_title_popup):
            ask("gone")
        window.remove_title_popup(window.document.project.titles[0].id)  # it has none
        assert window.document.undo_stack.count() == 0


class TestItsProperties:
    """The inspector, with nothing selected in the menu, then with one of its buttons."""

    @staticmethod
    def sections(window: MainWindow) -> list[str]:
        return [section.box.title() for section in window._props._sections]

    @staticmethod
    def owner_line(window: MainWindow) -> str:
        """The line that says which title has the menu; "" without it."""
        line = window._props._sections[0].box.findChild(QLabel, "popup-owner")
        return line.text() if isinstance(line, QLabel) else ""

    @staticmethod
    def select(window: MainWindow, label: str) -> ActionsEditor:
        """Selects the button ``label`` of the menu shown; its actions, in the inspector."""
        scene = window.current_scene()
        menu = scene.menu() if scene is not None else None
        assert scene is not None and menu is not None
        [button] = [each for each in menu.buttons() if each.label == label]
        scene.select_ids([button.id])
        [box] = [
            section.box
            for section in window._props._sections
            if section.box.title() == "Actions à la validation"
        ]
        [editor] = box.findChildren(ActionsEditor)
        return editor

    def test_it_says_whose_it_is_and_has_neither_name_nor_background_nor_music(
        self, window: MainWindow
    ) -> None:
        doc = window.document
        film = doc.project.titles[0]
        window.edit_title_popup(film.id)
        sections = self.sections(window)
        assert sections[0] == "Menu pop-up" and not {"Menu", "Fond", "Musique"} & set(sections)
        assert self.owner_line(window) == (
            "La touche Pop-up de la télécommande l'affiche sur « Film », qui continue : il n'a ni "
            "fond ni musique."
        )
        doc.apply_title_field(film.id, "name", "La mer")
        assert "« La mer »" in self.owner_line(window)
        doc.apply_title_field(film.id, "name", "<b>La</b> <img src='C:/x.png'>")
        line = window._props._sections[0].box.findChild(QLabel, "popup-owner")
        assert isinstance(line, QLabel) and "« <b>La</b> <img src='C:/x.png'> »" in line.text()
        assert line.textFormat() is Qt.TextFormat.PlainText  # as it was typed
        window.open_menu(doc.project.menus[0].id)
        others = self.sections(window)
        assert {"Menu", "Fond", "Musique"} <= set(others) and self.owner_line(window) == ""
        assert set(sections) - {"Menu pop-up"} == set(others) - {"Menu", "Fond", "Musique"}

    def test_a_title_named_by_its_file_does_not_widen_the_panel(
        self, window: MainWindow, qapp: QApplication
    ) -> None:
        # A new title has the name of its file, often one long word: a line that names it asked
        # for the width of that word, and the fields of the panel went past its edge.
        film = window.document.project.titles[0]
        window.edit_title_popup(film.id)
        name = "Le.Voyage.Extraordinaire.2024.MULTi.VFF.1080p.BluRay.x264-GROUPE"
        window.document.apply_title_field(film.id, "name", name)
        qapp.processEvents()
        assert f"« {name} »" in self.owner_line(window).replace("\u200b", "")  # whole
        assert window._props.horizontalScrollBar().maximum() == 0

    def test_its_size_is_the_one_of_the_disc_and_it_is_converted_with_it(
        self, window: MainWindow, menu_size_row: Callable[..., MenuSizeRow]
    ) -> None:
        doc = window.document
        film = doc.project.titles[0]
        window.edit_title_popup(film.id)
        popup, scene = popup_of(film), window.current_scene()
        assert scene is not None
        row = menu_size_row(window._props)
        assert (row.size, row.flagged) == ("1920 × 1080 (celle du disque)", False)
        window._set_disc_field("video_format", VideoFormat.HD_720)  # the choice of a list
        assert window.statusBar().currentMessage() == ("Disque en 1280 × 720, 3 menus convertis.")
        assert popup.size == (1280, 720) and scene.sceneRect().width() == 1280
        assert menu_size_row(window._props).size == "1280 × 720 (celle du disque)"
        window.act_undo.trigger()
        assert popup.size == (1920, 1080) and scene.sceneRect().width() == 1920
        doc.apply_menu_field(popup.id, "resolution", MenuResolution.HD_720)  # another project
        row = menu_size_row(window._props)
        assert (row.size, row.flagged) == ("1280 × 720", True)
        row.convert.click()
        assert popup.size == (1920, 1080) and not menu_size_row(window._props).flagged

    def test_the_actions_of_its_buttons_are_chosen_among_what_the_title_has(
        self, window: MainWindow
    ) -> None:
        doc = window.document
        film = doc.project.titles[0]
        window.edit_title_popup(film.id)
        editor = self.select(window, "2")
        assert editor._choice.currentText() == "2 · Milieu · 10:00"
        editor._choice.setCurrentIndex(0)
        editor._choice.activated.emit(0)
        second = popup_of(film).buttons()[1]
        assert second.actions[0].chapter_number == 1
        assert doc.undo_stack.undoText() == "Actions du bouton"
        window.act_undo.trigger()
        assert second.actions[0].chapter_number == 2
        assert editor._choice.currentText() == "2 · Milieu · 10:00"
        doc.apply_title_field(film.id, "chapters", [Chapter(time_ms=0), Chapter(time_ms=5_000)])
        assert editor._choice.currentText() == "2 · 0:05"  # the title changed: so does the list

    def test_the_button_that_closes_it_says_so(self, window: MainWindow) -> None:
        window.edit_title_popup(window.document.project.titles[0].id)
        editor = self.select(window, "Fermer")
        assert editor._list.item(0).text() == "Fermer le menu" and editor._list.count() == 1
        assert not editor._closes.isHidden()
        window.open_menu(window.document.project.menus[0].id)
        assert self.select(window, "Bonus")._closes.isHidden()  # a menu of the disc stays shown

    def test_a_button_has_the_thumbnail_section_only_to_take_one_away(
        self, window: MainWindow
    ) -> None:
        """A pop-up menu shows no picture of a video. A button that has one all the same (pasted
        from a menu of the disc) says so, and lets it be set back to none.
        """
        doc = window.document
        film = doc.project.titles[0]
        window.edit_title_popup(film.id)
        popup = popup_of(film)
        first, second = popup.buttons()[:2]
        doc.apply_element_field(popup.id, second.id, "thumbnail_title_id", film.id)
        self.select(window, first.label)
        assert "Vignette vidéo" not in self.sections(window)
        self.select(window, second.label)
        [box] = [
            section.box
            for section in window._props._sections
            if section.box.title() == "Vignette vidéo"
        ]
        assert any("ne montre pas l'image" in line.text() for line in box.findChildren(QLabel))
        assert box.findChildren(QLineEdit) == []  # no instant: the menu shows no picture
        [combo] = box.findChildren(ValueCombo)
        combo.setCurrentIndex(0)
        combo.activated.emit(0)
        assert second.thumbnail_title_id is None
        assert doc.undo_stack.undoText() == "Vignette"


# --------------------------------------------------------------------------- #
# The right-click menu of a title
# --------------------------------------------------------------------------- #
def right_click(window: MainWindow, kind: str, identifier: str) -> QMenu:
    """The menu of a right click on the title or the menu ``identifier`` (``kind`` "title" or
    "menu"), in the list of the panel on the left that shows it.
    """
    pane = window._navigation
    view = pane.video_list if kind == "title" else pane.menu_list
    row = view.visualItemRect(view.item(view.row_of(identifier)))
    return pane.context_menu(view, row.center())


def popup_entries(menu: QMenu) -> list[str]:
    return [action.text() for action in menu.actions() if "pop-up" in action.text()]


def choose(menu: QMenu, text: str) -> None:
    [entry] = [action for action in menu.actions() if action.text() == text]
    entry.trigger()


class TestTheMenuOfATitle:
    def test_it_makes_the_menu_then_opens_it_or_takes_it_away(
        self, window: MainWindow, asked: Asked
    ) -> None:
        doc = window.document
        film = doc.project.titles[0]
        clicked = right_click(window, "title", film.id)
        assert popup_entries(clicked) == ["Créer le menu pop-up"]
        choose(clicked, "Créer le menu pop-up")
        popup = popup_of(film)
        assert on_the_canvas(window) == popup.id
        window.open_menu(doc.project.menus[0].id)
        clicked = right_click(window, "title", film.id)
        assert popup_entries(clicked) == ["Modifier le menu pop-up", "Retirer le menu pop-up"]
        choose(clicked, "Modifier le menu pop-up")
        assert on_the_canvas(window) == popup.id and doc.undo_stack.count() == 1
        choose(right_click(window, "title", film.id), "Retirer le menu pop-up")
        assert film.popup is None and len(asked.questions) == 1

    def test_each_title_has_its_own(self, window: MainWindow) -> None:
        film, bonus = window.document.project.titles
        ops.add_popup(window.document, film.id)
        assert popup_entries(right_click(window, "title", bonus.id)) == ["Créer le menu pop-up"]

    def test_the_menu_of_a_menu_does_not_have_it(self, window: MainWindow) -> None:
        main = window.document.project.menus[0]
        assert popup_entries(right_click(window, "menu", main.id)) == []


# --------------------------------------------------------------------------- #
# The row of a title
# --------------------------------------------------------------------------- #
def row(window: MainWindow, title: Title) -> tuple[str, str, str]:
    """What the row of the title says after its name, its tooltip, and what a person who does not
    see it is told."""
    view = window._navigation.video_list
    item = view.item(view.row_of(title.id))
    told = str(item.data(Qt.ItemDataRole.AccessibleTextRole))
    return str(item.data(_DETAIL)), item.toolTip(), told


class Written(QPainter):
    """A painter that keeps the texts that it draws."""

    def __init__(self, image: QImage) -> None:
        super().__init__(image)
        self.texts: list[str] = []

    def drawText(self, *args: Any) -> None:
        self.texts.append(str(args[-1]))
        super().drawText(*args)


class TestTheRows:
    def test_a_title_that_has_one_says_so(self, window: MainWindow) -> None:
        doc = window.document
        film, bonus = doc.project.titles
        assert not any("pop-up" in text for title in (film, bonus) for text in row(window, title))
        ops.add_popup(doc, film.id)
        assert all("menu pop-up" in text for text in row(window, film))
        assert not any("pop-up" in text for text in row(window, bonus))
        doc.undo_stack.undo()
        assert not any("pop-up" in text for text in row(window, film))

    def test_it_is_said_first_since_a_narrow_row_cuts_the_end(self, window: MainWindow) -> None:
        """The state of a video also has its mark before the name, its duration is in the panel."""
        doc = window.document
        film, bonus = doc.project.titles
        ops.add_popup(doc, film.id)
        ops.add_popup(doc, bonus.id)
        assert row(window, film)[0] == "menu pop-up · 2 chapitres"
        assert row(window, bonus)[0] == "menu pop-up · non analysé"
        ops.set_disc_start(doc, film.id, True)
        assert row(window, film)[0] == "démarre le disque · menu pop-up · 2 chapitres"
        ops.set_disc_start(doc, bonus.id, True)
        assert row(window, bonus)[0] == "démarre le disque · menu pop-up"
        described = _title_detail(slot := Title(name="Épisode 3", popup=Menu()), "○", "à choisir")
        assert slot.source_path is None and described == "menu pop-up · (à choisir)"
        converted = Title(name="Film", source_path=Path("f.mkv"), popup=Menu())
        assert _title_detail(converted, "↻", "à convertir") == "menu pop-up · à convertir"

    def test_a_narrow_row_leaves_out_what_its_signs_say(self, window: MainWindow) -> None:
        """The words stay where there is room for them; a sign at the end of the row says that
        the title has a pop-up menu, whatever room there is.
        """
        doc = window.document
        film = doc.project.titles[0]
        videos = window._navigation.video_list

        def painted(width: int) -> tuple[list[str], QImage]:
            option = QStyleOptionViewItem()
            option.font = videos.font()
            option.fontMetrics = QFontMetrics(videos.font())
            option.rect = QRect(0, 0, width, 28)
            image = QImage(width, 28, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.black)
            painter = Written(image)
            index = videos.indexFromItem(videos.item(videos.row_of(film.id)))
            videos.itemDelegate().paint(painter, option, index)
            painter.end()
            return painter.texts, image

        def end_is_empty(image: QImage) -> bool:
            return all(
                image.pixelColor(x, y) == QColor("black")
                for x in range(image.width() - 25, image.width() - 6)
                for y in range(image.height())
            )

        assert end_is_empty(painted(400)[1])
        ops.add_popup(doc, film.id)
        texts, image = painted(400)
        assert texts == ["Film", "menu pop-up · 2 chapitres"] and not end_is_empty(image)
        texts, image = painted(180)
        assert texts == ["Film", "2 chapitres"] and not end_is_empty(image)


# --------------------------------------------------------------------------- #
# The command
# --------------------------------------------------------------------------- #
class TestTheCommand:
    def test_it_makes_the_menu_of_the_title_shown_then_opens_it(self, window: MainWindow) -> None:
        doc = window.document
        film, bonus = doc.project.titles
        command = window.act_title_popup
        assert not command.isEnabled() and command.text() == "Créer le menu pop-up"
        window.show_title(film.id)
        assert command.isEnabled() and command.text() == "Créer le menu pop-up"
        command.trigger()
        popup = popup_of(film)
        assert on_the_canvas(window) == popup.id and command.text() == "Modifier le menu pop-up"
        window.open_menu(doc.project.menus[0].id)
        command.trigger()
        assert on_the_canvas(window) == popup.id and doc.undo_stack.count() == 1
        window.show_title(bonus.id)
        assert command.text() == "Créer le menu pop-up"

    def test_it_follows_undo_and_redo(self, window: MainWindow) -> None:
        film = window.document.project.titles[0]
        window.show_title(film.id)
        window.act_title_popup.trigger()
        window.act_undo.trigger()
        assert window.act_title_popup.text() == "Créer le menu pop-up"
        window.act_redo.trigger()
        assert window.act_title_popup.text() == "Modifier le menu pop-up"

    def test_the_search_of_commands_offers_it_with_a_title_shown(self, window: MainWindow) -> None:
        search = window._header.search
        assert "Créer le menu pop-up" not in search.search("pop-up")  # without a title, disabled
        window.show_title(window.document.project.titles[0].id)
        assert "Créer le menu pop-up" in search.search("pop-up")
        window.act_title_popup.trigger()
        assert "Modifier le menu pop-up" in search.search("pop-up")


def test_the_button_that_closes_it_has_no_action(doc: ProjectDocument, film: Title) -> None:
    """What the interface calls "Fermer le menu" is a button that does nothing."""
    ops.add_popup(doc, film.id)
    close = popup_of(film).buttons()[-1]
    assert isinstance(close, Button) and close.label == "Fermer" and close.actions == []


class TestWhatWasDone:
    def test_the_status_bar_says_it_and_how_to_undo(self, window: MainWindow) -> None:
        film = window.document.project.titles[0]
        keys = window.act_undo.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        undo = f"({keys} pour revenir en arrière)."
        said = window.statusBar().currentMessage
        window.make_title_popup(film.id)
        assert said() == f"Menu pop-up de « {film.name} » créé {undo}"
        window.make_title_popup(film.id)
        assert said() == f"Menu pop-up de « {film.name} » refait {undo}"
        window._navigation.deleteRequested.emit("title", film.id)  # Delete, or the right click
        assert said() == f"Titre « {film.name} » supprimé {undo}"
