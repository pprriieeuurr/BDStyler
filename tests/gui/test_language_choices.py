"""The sound and subtitles chosen by their language in the desktop editor: the actions editor, the
words that describe the action, and the languages offered."""

from __future__ import annotations

from pathlib import Path

import pytest
import shiboken6
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.bdmv.plan import track_languages
from bdstyler.gui.descriptions import describe_action
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.properties_panel import ActionsEditor, PropertiesPanel
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Menu,
    Project,
    SubtitleTrack,
    Title,
    TrackSelection,
)
from bdstyler.models.media import AudioStreamInfo, MediaInfo


def sounds(*languages: str) -> list[TrackSelection]:
    return [
        TrackSelection(stream_index=place, language=language)
        for place, language in enumerate(languages, 1)
    ]


@pytest.fixture
def project(sample_project: Project) -> Project:
    """The sample, its film in French and English (sound and subtitles), its bonus in English then
    French.
    """
    film, bonus = sample_project.titles
    film.audio_tracks = sounds("fra", "eng")
    film.subtitle_tracks = [SubtitleTrack(path=Path("fra.srt"), language="fre")]
    bonus.audio_tracks = sounds("eng", "fre")
    bonus.subtitle_tracks = [
        SubtitleTrack(path=Path("eng.srt"), language="eng"),
        SubtitleTrack(path=Path("und.srt"), language="und"),
    ]
    return sample_project


def sound_in(language: str) -> Action:
    return Action(kind=ActionKind.SET_AUDIO, language=language)


def editor_of(
    project: Project, action: Action, owner: Title | None = None
) -> tuple[ActionsEditor, list[list[Action]]]:
    editor = ActionsEditor()
    editor.set_data([action], project, owner)
    emitted: list[list[Action]] = []
    editor.changed.connect(emitted.append)
    return editor, emitted


def by(editor: ActionsEditor, language: bool) -> None:
    editor._by.activated.emit(1 if language else 0)


def languages(editor: ActionsEditor) -> list[str]:
    return [editor._language.itemText(row) for row in range(editor._language.count())]


class TestTheLanguagesOffered:
    def test_those_of_the_tracks_of_the_disc_as_the_disc_names_them(self, project: Project) -> None:
        assert track_languages(project, ActionKind.SET_AUDIO) == ["fre", "eng"]
        assert track_languages(project, ActionKind.SET_SUBTITLE) == ["fre", "eng"]

    def test_only_the_tracks_burned_and_the_first_sound_if_none_is_checked(
        self, project: Project
    ) -> None:
        film, bonus = project.titles
        film.audio_tracks = []
        film.media = MediaInfo(
            path=film.source_path,
            audio=[
                AudioStreamInfo(index=1, language="spa"),
                AudioStreamInfo(index=2, language="ger"),
            ],
        )
        bonus.audio_tracks[1].enabled = False
        bonus.subtitle_tracks[0].enabled = False
        assert track_languages(project, ActionKind.SET_AUDIO) == ["spa", "eng"]
        assert track_languages(project, ActionKind.SET_SUBTITLE) == ["fre"]


class TestTheEditor:
    def test_a_sound_by_number_then_by_language(self, qapp: QApplication, project: Project) -> None:
        editor, emitted = editor_of(project, Action(kind=ActionKind.SET_AUDIO, stream_number=2))
        assert not editor._by.isHidden() and editor._language.isHidden()
        assert not editor._number.isHidden() and editor._number.value() == 2
        by(editor, True)
        assert emitted[-1] == [sound_in("fre")]
        assert not editor._language.isHidden() and editor._number.isHidden()
        assert languages(editor) == ["Français", "English"]
        assert editor._list.item(0).text() == "Choisir la piste audio : Français"
        editor._language.activated.emit(1)
        assert emitted[-1] == [sound_in("eng")]
        by(editor, False)
        assert emitted[-1] == [Action(kind=ActionKind.SET_AUDIO, stream_number=1)]
        assert editor._language.isHidden() and not editor._number.isHidden()

    def test_subtitles_by_language(self, qapp: QApplication, project: Project) -> None:
        editor, emitted = editor_of(project, Action(kind=ActionKind.SET_SUBTITLE))
        assert editor._number.text() == "Désactivés"
        by(editor, True)
        assert emitted[-1] == [Action(kind=ActionKind.SET_SUBTITLE, language="fre")]
        assert editor._list.item(0).text() == "Choisir les sous-titres : Français"
        by(editor, False)
        assert emitted[-1] == [Action(kind=ActionKind.SET_SUBTITLE)]  # off again

    def test_no_language_known(self, qapp: QApplication, project: Project) -> None:
        for title in project.titles:
            title.audio_tracks = sounds("und")
        editor, _ = editor_of(project, Action(kind=ActionKind.SET_AUDIO, stream_number=1))
        assert not editor._by.isHidden() and not editor._by.isEnabled()
        assert editor._by.toolTip() == "Aucune piste des titres n'a de langue connue."

    def test_a_language_that_no_track_has_any_more(
        self, qapp: QApplication, project: Project
    ) -> None:
        editor, emitted = editor_of(project, sound_in("ger"))
        assert editor._by.isEnabled()
        assert languages(editor) == ["Français", "English", "Deutsch · (introuvable)"]
        assert editor._language.currentIndex() == 2
        assert emitted == []  # shown, not changed

    def test_the_other_kinds_have_no_language(self, qapp: QApplication, project: Project) -> None:
        editor, _ = editor_of(project, sound_in("fre"))
        editor._kind.activated.emit(1)  # read a title
        assert editor._by.isHidden() and editor._language.isHidden()

    def test_a_pop_up_menu_chooses_by_number(self, qapp: QApplication, project: Project) -> None:
        film = project.titles[0]
        editor, _ = editor_of(project, Action(kind=ActionKind.SET_AUDIO, stream_number=2), film)
        assert editor._by.isHidden() and not editor._choice.isHidden()

    def test_a_language_in_a_pop_up_menu_is_shown_and_can_go_back(
        self, qapp: QApplication, project: Project
    ) -> None:
        film = project.titles[0]
        editor, emitted = editor_of(project, sound_in("eng"), film)
        assert not editor._by.isHidden() and editor._language.currentText() == "English"
        assert editor._choice.isHidden() and editor._number.isHidden()
        by(editor, False)
        assert emitted[-1] == [Action(kind=ActionKind.SET_AUDIO, stream_number=1)]
        assert editor._by.isHidden() and not editor._choice.isHidden()


class TestInWords:
    def test_the_language_by_its_name(self, project: Project) -> None:
        film = project.titles[0]
        said = [
            describe_action(project, action, film)
            for action in (
                sound_in("fra"),
                Action(kind=ActionKind.SET_SUBTITLE, language="eng"),
                sound_in("zzz"),
            )
        ]
        assert said == [
            "Choisir la piste audio : Français",
            "Choisir les sous-titres : English",
            "Choisir la piste audio : zzz",
        ]


@pytest.fixture
def window(qapp: QApplication, project: Project) -> MainWindow:
    win = MainWindow(ProjectDocument(project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    qapp.processEvents()
    return win


def button_of(window: MainWindow) -> Button:
    button = window.document.project.menus[0].get_button("btn-play")
    assert button is not None
    return button


class TestTheWindow:
    def test_the_inspector_writes_the_language_in_undo_steps(
        self, qapp: QApplication, window: MainWindow
    ) -> None:
        document = window.document
        button_of(window).actions = [Action(kind=ActionKind.SET_AUDIO, stream_number=2)]
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        qapp.processEvents()
        editor = window.findChild(ActionsEditor)
        assert editor is not None
        by(editor, True)
        qapp.processEvents()
        assert button_of(window).actions == [sound_in("fre")]
        editor._language.activated.emit(1)
        qapp.processEvents()
        assert button_of(window).actions == [sound_in("eng")]
        document.undo_stack.undo()
        document.undo_stack.undo()
        qapp.processEvents()
        assert button_of(window).actions == [Action(kind=ActionKind.SET_AUDIO, stream_number=2)]


@pytest.mark.parametrize("language_name", i18n.available_languages())
def test_the_narrowest_panel_does_not_scroll_sideways(
    qapp: QApplication, project: Project, language: None, language_name: str
) -> None:
    assert i18n.install(language_name) == language_name
    button = project.menus[0].get_button("btn-play")
    assert button is not None
    button.actions = [sound_in("ger")]  # none has it: the longest entry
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


def test_a_popup_menu_of_the_window_keeps_numbers(qapp: QApplication, project: Project) -> None:
    """The owner of the pop-up menu reaches the editor: no row for the language there."""
    film = project.titles[0]
    film.popup = Menu(
        elements=[
            Button(id="p", label="VF", actions=[Action(kind=ActionKind.SET_AUDIO, stream_number=1)])
        ]
    )
    panel = PropertiesPanel()
    panel.set_context(ProjectDocument(project), film.popup.id, ["p"])
    panel.show()
    qapp.processEvents()
    try:
        editor = panel.findChild(ActionsEditor)
        assert editor is not None
        assert editor._by.isHidden() and not editor._choice.isHidden()
    finally:
        panel.hide()
        shiboken6.delete(panel)
