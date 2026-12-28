"""The texts that show the name of a video, in the window (issue 42): the Properties panel, undo,
and the list of names on the New page and on an open project."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QClipboard, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QStyle,
    QStyleOptionComboBox,
)

from bdstyler.core.title_names import linked_elements
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.properties_panel import ValueCombo
from bdstyler.gui.shell.file_view import NEW, FileView, _value
from bdstyler.models import Button, MenuElement, Project, TextElement


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> Iterator[MainWindow]:
    window = MainWindow(ProjectDocument(sample_project), restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.show_information = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    yield window
    window.document.undo_stack.setClean()
    window.close()


def names_file(folder: Path, *names: str) -> Path:
    path = folder / "noms.txt"
    path.write_text("\n".join(names), encoding="utf-8")
    return path


def heading(window: MainWindow) -> TextElement:
    return next(
        element
        for element in window.document.project.menus[0].elements
        if isinstance(element, TextElement)
    )


def bonus_button(window: MainWindow) -> Button:
    found = window.document.project.menus[0].get_element("btn-extras")
    assert isinstance(found, Button)
    return found


def select(window: MainWindow, element_id: str) -> MenuElement:
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids([element_id])
    QApplication.processEvents()
    element = scene.menu().get_element(element_id)
    assert element is not None
    return element


def combo_of(window: MainWindow) -> ValueCombo:
    found = window._props.findChild(ValueCombo, "videoName")
    assert isinstance(found, ValueCombo)
    return found


def choose(combo: ValueCombo, title_id: str | None) -> None:
    """Chooses the video in the list, as a click on it does."""
    index = next(i for i in range(combo.count()) if combo.value_at(i) == title_id)
    combo.setCurrentIndex(index)
    combo.activated.emit(index)
    QApplication.processEvents()


def cut_short(combo: QComboBox) -> bool:
    """Whether the list shows its value with "…" (see :meth:`ValueCombo.paintEvent`)."""
    option = QStyleOptionComboBox()
    combo.initStyleOption(option)
    room = combo.style().subControlRect(
        QStyle.ComplexControl.CC_ComboBox,
        option,
        QStyle.SubControl.SC_ComboBoxEditField,
        combo,
    )
    shown = combo.fontMetrics().elidedText(
        combo.currentText(), Qt.TextElideMode.ElideRight, room.width() - 2
    )
    return shown != combo.currentText()


def film_and_bonus(window: MainWindow) -> tuple[str, str]:
    film, bonus = window.document.project.titles
    return film.id, bonus.id


class TestPanel:
    def test_the_row_of_the_name_narrows_no_list(self, window: MainWindow) -> None:
        """Beside its label, the longest of the panel, the list and those of the rows below it
        showed "(none…)" cut short.
        """
        for element_id in ("btn-extras", heading(window).id):
            select(window, element_id)
            lists = [each for each in window._props.findChildren(QComboBox) if each.isVisible()]
            assert combo_of(window) in lists
            # a font wider than the interface's, as DejaVu Sans, cuts this entry anyway
            none = "(aucune — texte seul)"
            wide = combo_of(window).fontMetrics().horizontalAdvance(none) > 134
            assert {each.currentText() for each in lists if cut_short(each)} <= {
                none if wide else ""
            }

    def test_a_text_shows_the_name_of_the_video_chosen(self, window: MainWindow) -> None:
        film, _bonus = film_and_bonus(window)
        text = select(window, heading(window).id)
        assert isinstance(text, TextElement)
        combo = combo_of(window)
        assert combo.value_at(combo.currentIndex()) is None

        choose(combo, film)

        assert (text.text, text.name_title_id) == ("Film", film)
        assert combo_of(window).value_at(combo_of(window).currentIndex()) == film
        window.document.undo_stack.undo()
        assert (text.text, text.name_title_id) == ("Mon disque Blu-ray", None)

    def test_a_button_follows_its_video(self, window: MainWindow) -> None:
        film, _bonus = film_and_bonus(window)
        button = select(window, "btn-extras")
        assert isinstance(button, Button)

        choose(combo_of(window), film)

        assert (button.label, button.name_title_id) == ("Film", film)

    def test_another_text_written_in_the_panel_lets_the_video_go(self, window: MainWindow) -> None:
        film, _bonus = film_and_bonus(window)
        text = select(window, heading(window).id)
        assert isinstance(text, TextElement)
        choose(combo_of(window), film)

        editor = window._props.findChild(QPlainTextEdit)
        assert isinstance(editor, QPlainTextEdit)
        editor.selectAll()
        editor.insertPlainText("Autre")
        QApplication.processEvents()

        assert (text.text, text.name_title_id) == ("Autre", None)
        assert combo_of(window).value_at(combo_of(window).currentIndex()) is None
        window.document.undo_stack.undo()
        assert (text.text, text.name_title_id) == ("Film", film)

    def test_a_label_written_in_the_panel_lets_the_video_go(self, window: MainWindow) -> None:
        film, _bonus = film_and_bonus(window)
        button = select(window, "btn-extras")
        assert isinstance(button, Button)
        choose(combo_of(window), film)

        field = next(
            line for line in window._props.findChildren(QLineEdit) if line.text() == "Film"
        )
        field.setText("Autre")
        field.textEdited.emit("Autre")
        QApplication.processEvents()

        assert (button.label, button.name_title_id) == ("Autre", None)

    def test_a_label_typed_then_undone_in_its_field_follows_the_video_again(
        self, window: MainWindow
    ) -> None:
        film, _bonus = film_and_bonus(window)
        button = select(window, "btn-extras")
        assert isinstance(button, Button)
        choose(combo_of(window), film)
        stack = window.document.undo_stack
        before = stack.index()
        field = next(
            line for line in window._props.findChildren(QLineEdit) if line.text() == "Film"
        )
        field.setFocus()
        field.end(False)

        QTest.keyClicks(field, "!")
        assert (button.label, button.name_title_id) == ("Film!", None)
        field.undo()  # Ctrl+Z inside the field
        QApplication.processEvents()

        assert (button.label, button.name_title_id) == ("Film", film)
        assert stack.index() == before  # nothing left to undo for it

    def test_a_name_with_a_no_break_space_stays_followed_after_a_character_taken_back(
        self, window: MainWindow
    ) -> None:
        film, _bonus = film_and_bonus(window)
        window.document.project.titles[0].name = "Voyage\u00a0: Paris"  # French typography
        text = select(window, heading(window).id)
        assert isinstance(text, TextElement)
        choose(combo_of(window), film)
        stack = window.document.undo_stack
        before = stack.index()
        editor = window._props.findChild(QPlainTextEdit)
        assert isinstance(editor, QPlainTextEdit)
        editor.moveCursor(QTextCursor.MoveOperation.End)

        QTest.keyClicks(editor, "x")
        QTest.keyClick(editor, Qt.Key.Key_Backspace)

        assert (text.text, text.name_title_id) == ("Voyage\u00a0: Paris", film)
        assert stack.index() == before


class TestRename:
    def test_renaming_a_video_renames_the_texts_that_show_it(self, window: MainWindow) -> None:
        film, _bonus = film_and_bonus(window)
        heading(window).name_title_id = film
        stack = window.document.undo_stack
        before = stack.index()

        stack.push(SetFieldCommand.for_title(window.document, film, "name", "Été", "renommer"))

        assert heading(window).text == "Été"
        stack.undo()
        assert (heading(window).text, window.document.project.titles[0].name) == (
            "Mon disque Blu-ray",
            "Film",
        )
        stack.redo()
        assert heading(window).text == "Été"
        assert stack.index() == before + 1

    def test_a_name_typed_letter_by_letter_is_one_step(self, window: MainWindow) -> None:
        film, _bonus = film_and_bonus(window)
        heading(window).name_title_id = film
        stack = window.document.undo_stack
        before = stack.index()

        for name in ("É", "Ét", "Été"):
            stack.push(
                SetFieldCommand.for_title(
                    window.document, film, "name", name, "renommer", mergeable=True
                )
            )

        assert heading(window).text == "Été"
        assert stack.index() == before + 1
        stack.undo()
        assert heading(window).text == "Mon disque Blu-ray"


class TestNamesFromAList:
    def test_the_videos_of_the_project_take_the_names(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        path = names_file(tmp_path, "Mariage", "Coulisses", "de trop")
        window.choose_names_file = lambda previous: path
        stack = window.document.undo_stack
        before = stack.index()

        window.act_name_videos.trigger()

        project = window.document.project
        assert [title.name for title in project.titles] == ["Mariage", "Coulisses"]
        extras = bonus_button(window)  # "Bonus" bore the name of the video that it plays
        assert (extras.label, extras.name_title_id) == ("Coulisses", project.titles[1].id)
        assert window.settings_store.settings.names_file == path
        message = window.statusBar().currentMessage()
        assert "noms.txt" in message and "2 vidéos" in message and "1 nom de trop" in message
        assert stack.index() == before + 1
        stack.undo()
        assert [title.name for title in project.titles] == ["Film", "Bonus"]
        extras = bonus_button(window)
        assert (extras.label, extras.name_title_id) == ("Bonus", None)

    def test_no_file_chosen_changes_nothing(self, window: MainWindow) -> None:
        window.choose_names_file = lambda previous: None
        window.act_name_videos.trigger()
        assert window.document.undo_stack.count() == 0

    def test_a_list_that_cannot_be_read_is_said(self, window: MainWindow, tmp_path: Path) -> None:
        shown: list[str] = []
        window.report_error = lambda title, text: shown.append(text)
        window.choose_names_file = lambda previous: tmp_path / "absente.txt"

        window.act_name_videos.trigger()

        assert shown and "absente.txt" in shown[0]
        assert window.settings_store.settings.names_file is None


class TestNewProject:
    def test_a_new_project_takes_the_names_of_the_list(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        path = names_file(tmp_path, "Notre mariage", "Essais")
        window.keep_names_file(path, True)

        window.new_from_template("movie-bonuses")

        project = window.document.project
        assert [title.name for title in project.titles][:2] == ["Notre mariage", "Essais"]
        texts = [
            element.text
            for menu in project.menus
            for element in menu.elements
            if isinstance(element, TextElement)
        ]
        assert "Notre mariage" in texts
        assert list(linked_elements(project, project.titles[0].id))
        assert "noms.txt" in window.statusBar().currentMessage()

    def test_without_the_box_the_list_is_left(self, window: MainWindow, tmp_path: Path) -> None:
        window.keep_names_file(names_file(tmp_path, "Autre nom"), False)
        window.new_from_template("movie")
        assert window.document.project.titles[0].name != "Autre nom"

    def test_a_list_that_is_gone_is_said_and_the_project_made(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        shown: list[str] = []
        window.show_information = lambda title, text: shown.append(text)
        window.keep_names_file(tmp_path / "absente.txt", True)

        window.new_from_template("movie")

        assert shown and "absente.txt" in shown[0]
        assert window.document.project.titles

    def test_the_empty_project_reads_no_list(self, window: MainWindow, tmp_path: Path) -> None:
        window.keep_names_file(tmp_path / "absente.txt", True)
        window.new_from_template("blank")  # no video: nothing is read, nothing is said
        assert window.document.project.titles == []


class TestNewPage:
    def test_the_row_of_the_list_is_there_for_templates_with_videos(
        self, window: MainWindow
    ) -> None:
        window.open_backstage(NEW)
        view = window.file_view
        view.gallery.setCurrentRow(0)  # the empty project
        QApplication.processEvents()
        assert not view.names_row.isVisibleTo(view)
        select_template(view, "movie")
        assert view.names_row.isVisibleTo(view)

    def test_checking_the_box_asks_for_a_list_and_keeps_it(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        path = names_file(tmp_path, "Un")
        asked: list[Path | None] = []

        def pick(previous: Path | None) -> Path:
            asked.append(previous)
            return path

        window.choose_names_file = pick
        window.open_backstage(NEW)
        view = window.file_view
        select_template(view, "movie")
        box = view.names_row.box
        assert isinstance(box, QCheckBox) and not box.isChecked()

        box.click()

        assert asked == [None]
        assert box.isChecked()
        settings = window.settings_store.settings
        assert (settings.names_file, settings.use_names_file) == (path, True)
        assert view.names_row.path.text() == str(path)
        box.click()
        assert not window.settings_store.settings.use_names_file

    def test_the_box_stays_unchecked_when_no_list_is_chosen(self, window: MainWindow) -> None:
        window.choose_names_file = lambda previous: None
        window.open_backstage(NEW)
        select_template(window.file_view, "movie")

        window.file_view.names_row.box.click()

        assert not window.file_view.names_row.box.isChecked()
        assert not window.settings_store.settings.use_names_file

    def test_a_list_that_is_gone_is_shown_as_such(self, window: MainWindow, tmp_path: Path) -> None:
        window.keep_names_file(tmp_path / "absente.txt", True)
        window.open_backstage(NEW)
        assert "introuvable" in window.file_view.names_row.path.text()


def select_template(view: FileView, key: str) -> None:
    for row in range(view.gallery.count()):
        item = view.gallery.item(row)
        if _value(item) == key:
            view.gallery.setCurrentItem(item)
            QApplication.processEvents()
            return
    raise AssertionError(f"no template {key!r}")


class TestCopy:
    def test_a_copy_made_before_a_rename_is_pasted_with_the_name_of_now(
        self, window: MainWindow, offscreen_clipboard: QClipboard
    ) -> None:
        film, _bonus = film_and_bonus(window)
        text = select(window, heading(window).id)
        choose(combo_of(window), film)
        assert window.copy_selection() == 1
        window.document.undo_stack.push(
            SetFieldCommand.for_title(window.document, film, "name", "Été", "renommer")
        )

        [pasted] = window.paste()

        element = window.document.project.menus[0].get_element(pasted)
        assert isinstance(element, TextElement)
        assert (element.id != text.id, element.text, element.name_title_id) == (True, "Été", film)

    def test_a_text_of_its_own_is_pasted_as_it_was(
        self, window: MainWindow, offscreen_clipboard: QClipboard
    ) -> None:
        film, _bonus = film_and_bonus(window)
        heading(window).name_title_id = film  # a placeholder, not the name of the video
        select(window, heading(window).id)
        window.copy_selection()

        [pasted] = window.paste()

        element = window.document.project.menus[0].get_element(pasted)
        assert isinstance(element, TextElement)
        assert (element.text, element.name_title_id) == ("Mon disque Blu-ray", film)


class TestSidebarHeading:
    def test_a_right_click_on_the_heading_of_the_titles_offers_the_list_of_names(
        self, window: MainWindow
    ) -> None:
        menu = window._navigation.titles_menu()
        offered = {action.text() for action in menu.actions() if action.isEnabled()}
        assert "Nommer les vidéos d'après une liste…" in offered
        menu.deleteLater()
