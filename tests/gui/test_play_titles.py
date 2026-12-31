"""The titles that a button plays one after the other, in the desktop editor: the actions editor
(its list of titles to check and order), the words that describe the action, and the lists kept
right when a title is deleted."""

from __future__ import annotations

from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QListWidget

from bdstyler import i18n
from bdstyler.gui import operations as ops
from bdstyler.gui.descriptions import describe_action
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.properties_panel import ActionsEditor, PropertiesPanel
from bdstyler.models import Action, ActionKind, Button, Project, Title


@pytest.fixture
def project(sample_project: Project) -> Project:
    """The sample with two more titles: "Film", "Bonus", "Épisode 3", "Épisode 4"."""
    for number in (3, 4):
        sample_project.add_title(
            Title(name=f"Épisode {number}", source_path=Path(f"films/{number}.mkv"))
        )
    return sample_project


def ids(project: Project) -> list[str]:
    return [title.id for title in project.titles]


def in_turn(*title_ids: str) -> Action:
    return Action(kind=ActionKind.PLAY_TITLES, title_ids=list(title_ids))


def editor_of(project: Project, action: Action) -> tuple[ActionsEditor, list[list[Action]]]:
    editor = ActionsEditor()
    editor.set_data([action], project)
    emitted: list[list[Action]] = []
    editor.changed.connect(emitted.append)
    return editor, emitted


def rows(editor: ActionsEditor) -> list[tuple[str, bool]]:
    titles = editor._titles
    return [
        (titles.item(row).text(), titles.item(row).checkState() == Qt.CheckState.Checked)
        for row in range(titles.count())
    ]


def check(editor: ActionsEditor, row: int, on: bool) -> None:
    state = Qt.CheckState.Checked if on else Qt.CheckState.Unchecked
    editor._titles.item(row).setCheckState(state)


class TestTheListOfTitles:
    def test_the_titles_played_are_checked_and_numbered(
        self, qapp: QApplication, project: Project
    ) -> None:
        film, _, third, _ = ids(project)
        editor, _ = editor_of(project, in_turn(film, third))
        assert not editor._titles_box.isHidden() and not editor._titles_label.isHidden()
        assert editor._target.isHidden() and editor._number.isHidden()
        assert rows(editor) == [
            ("1 · Film", True),
            ("Bonus", False),
            ("2 · Épisode 3", True),
            ("Épisode 4", False),
        ]
        assert editor._list.item(0).text() == "Lire à la suite : « Film », « Épisode 3 »"

    def test_the_order_of_play_places_the_titles(
        self, qapp: QApplication, project: Project
    ) -> None:
        """The titles not played keep their places; those played take theirs in their order."""
        film, _, third, _ = ids(project)
        editor, _ = editor_of(project, in_turn(third, film))
        assert [text for text, _ in rows(editor)] == [
            "1 · Épisode 3",
            "Bonus",
            "2 · Film",
            "Épisode 4",
        ]

    def test_checking_adds_a_title_where_it_is(self, qapp: QApplication, project: Project) -> None:
        film, bonus, third, _ = ids(project)
        editor, emitted = editor_of(project, in_turn(film, third))
        check(editor, 1, True)
        assert emitted[-1] == [in_turn(film, bonus, third)]
        assert rows(editor)[1] == ("2 · Bonus", True)
        check(editor, 0, False)
        assert emitted[-1] == [in_turn(bonus, third)]
        assert [text for text, _ in rows(editor)] == [
            "Film",
            "1 · Bonus",
            "2 · Épisode 3",
            "Épisode 4",
        ]
        editor.set_data(emitted[-1], project)  # what the inspector does with a change
        assert next(text for text, _ in rows(editor)) == "Film"  # the rows stay

    def test_the_arrows_change_the_order_of_play(
        self, qapp: QApplication, project: Project
    ) -> None:
        film, _, third, _ = ids(project)
        editor, emitted = editor_of(project, in_turn(film, third))
        editor._titles.setCurrentRow(1)  # not played: nothing to move
        assert not editor._title_up.isEnabled() and not editor._title_down.isEnabled()
        editor._titles.setCurrentRow(0)
        assert not editor._title_up.isEnabled() and editor._title_down.isEnabled()
        editor._title_down.click()
        assert emitted[-1] == [in_turn(third, film)]
        assert editor._titles.currentRow() == 2  # the title moved stays the current one
        assert rows(editor)[0] == ("1 · Épisode 3", True)
        assert editor._title_up.isEnabled() and not editor._title_down.isEnabled()
        editor._title_up.click()
        assert emitted[-1] == [in_turn(film, third)]

    def test_a_title_that_is_gone_shows(self, qapp: QApplication, project: Project) -> None:
        film = ids(project)[0]
        editor, emitted = editor_of(project, in_turn(film, "disparu"))
        assert rows(editor)[-1] == ("2 · (introuvable)", True)
        check(editor, 4, False)
        assert emitted[-1] == [in_turn(film)]

    def test_switching_to_it_takes_every_title(self, qapp: QApplication, project: Project) -> None:
        editor, emitted = editor_of(
            project, Action(kind=ActionKind.JUMP_TITLE, title_id=ids(project)[1])
        )
        assert editor._titles_box.isHidden()
        kinds = [editor._kind.value_at(index) for index in range(editor._kind.count())]
        editor._kind.activated.emit(kinds.index(ActionKind.PLAY_TITLES))
        assert emitted[-1] == [in_turn(*ids(project))]
        assert [checked for _, checked in rows(editor)] == [True] * 4

    def test_long_names_are_cut_short_not_scrolled(
        self, qapp: QApplication, project: Project
    ) -> None:
        project.titles[0].name = "Un très long nom de vidéo " * 8
        editor, _ = editor_of(project, in_turn(*ids(project)))
        editor.resize(260, 700)
        editor.show()
        qapp.processEvents()
        titles: QListWidget = editor._titles
        assert not titles.horizontalScrollBar().isVisible()
        width = titles.viewport().width()
        assert all(
            titles.visualItemRect(titles.item(row)).right() <= width
            for row in range(titles.count())
        )
        assert titles.item(0).toolTip() == project.titles[0].name
        assert 0 < titles.height() <= 144


class TestInWords:
    def test_the_first_titles_by_name(self, qapp: QApplication, project: Project) -> None:
        film, bonus, third, fourth = ids(project)
        said = [
            describe_action(project, in_turn(*chosen))
            for chosen in ([film], [film, bonus, third, fourth], [], ["disparu", film])
        ]
        assert said == [
            "Lire à la suite : « Film »",
            "Lire à la suite : « Film », « Bonus », « Épisode 3 » et 1 autre",
            "Lire des titres à la suite (aucun)",
            "Lire à la suite : (titre introuvable), « Film »",
        ]


@pytest.fixture
def window(qapp: QApplication, project: Project) -> MainWindow:
    win = MainWindow(ProjectDocument(project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    qapp.processEvents()
    return win


def button_of(window: MainWindow, button_id: str) -> Button:
    button = window.document.project.menus[0].get_button(button_id)
    assert button is not None
    return button


class TestTheWindow:
    def test_the_inspector_edits_the_list_in_undo_steps(
        self, qapp: QApplication, window: MainWindow
    ) -> None:
        document = window.document
        film, _, third, fourth = ids(document.project)
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        qapp.processEvents()
        editor = window.findChild(ActionsEditor)
        assert editor is not None
        kinds = [editor._kind.value_at(index) for index in range(editor._kind.count())]
        editor._kind.activated.emit(kinds.index(ActionKind.PLAY_TITLES))
        qapp.processEvents()
        assert button_of(window, "btn-play").actions == [in_turn(*ids(document.project))]
        check(editor, 1, False)
        qapp.processEvents()
        assert button_of(window, "btn-play").actions == [in_turn(film, third, fourth)]
        document.undo_stack.undo()
        qapp.processEvents()
        assert button_of(window, "btn-play").actions == [in_turn(*ids(document.project))]
        document.undo_stack.undo()
        qapp.processEvents()
        assert button_of(window, "btn-play").actions[0].kind is ActionKind.JUMP_TITLE

    def test_a_title_deleted_leaves_the_lists_and_comes_back(
        self, qapp: QApplication, window: MainWindow
    ) -> None:
        document = window.document
        film, bonus, third, _ = ids(document.project)
        button = button_of(window, "btn-play")
        button.actions = [in_turn(film, bonus, third)]
        ops.delete_title(document, bonus)
        assert button_of(window, "btn-play").actions == [in_turn(film, third)]
        document.undo_stack.undo()
        assert button_of(window, "btn-play").actions == [in_turn(film, bonus, third)]
        assert [title.id for title in document.project.titles][1] == bonus


@pytest.mark.parametrize("language_name", i18n.available_languages())
def test_the_narrowest_panel_does_not_scroll_sideways(
    qapp: QApplication, project: Project, language: None, language_name: str
) -> None:
    assert i18n.install(language_name) == language_name
    button = project.menus[0].get_button("btn-play")
    assert button is not None
    project.titles[0].name = "Un très long nom de vidéo " * 4
    button.actions = [in_turn(*ids(project))]
    panel = PropertiesPanel()
    panel.set_context(ProjectDocument(project), project.menus[0].id, [button.id])
    panel.resize(panel.minimumWidth(), 500)
    panel.show()
    qapp.processEvents()
    try:
        assert panel.horizontalScrollBar().maximum() == 0
    finally:
        panel.hide()
        shiboken6.delete(panel)
