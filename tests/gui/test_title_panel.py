"""The "Title" panel: undoable operations, chapter editor, audio tracks, window."""

from __future__ import annotations

import dataclasses
import itertools
import re
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAccessible, QClipboard
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFormLayout, QLabel, QWidget

from bdstyler import i18n
from bdstyler.bdmv.plan import MAX_AUDIO_TRACKS, MAX_SUBTITLE_TRACKS
from bdstyler.core import chapter_files, media_import
from bdstyler.core.chapters import ChapterError
from bdstyler.core.tracks import TrackError
from bdstyler.encoders.ffprobe import PictureDelay
from bdstyler.gui import chapter_editor
from bdstyler.gui import operations as ops
from bdstyler.gui.background import run_task
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell import sidebar
from bdstyler.gui.shell.inspector import PROPERTIES
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.i18n import tr
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    AudioMode,
    AudioStreamInfo,
    EncodingMode,
    MediaInfo,
    Project,
    SourceChapter,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoStreamInfo,
)
from bdstyler.tasks import OperationCancelled, TaskContext

from .title_subtitle_support import analysed_film, written_srt


def film_media(path: Path = Path("films/demo.mkv")) -> MediaInfo:
    """One hour of movie: compliant AC-3 5.1, TrueHD 7.1, PGS subtitles, two chapters."""
    return MediaInfo(
        path=path,
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0,
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_23_976,
            pixel_format="yuv420p",
        ),
        audio=[
            AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000, language="fre"),
            AudioStreamInfo(index=2, codec="truehd", channels=8, language="eng"),
        ],
        subtitles=[SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre")],
        chapters=[SourceChapter(time_ms=0, title="Ouverture"), SourceChapter(time_ms=300_000)],
    )


def accessible_name(widget: QWidget) -> str:
    """What a screen reader calls ``widget``."""
    found = QAccessible.queryAccessibleInterface(widget)
    return str(found.text(QAccessible.Text.Name))


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    film = sample_project.titles[0]
    film.media = film_media()
    film.audio_tracks = media_import.audio_tracks_for(film.media)
    film.subtitle_tracks = media_import.subtitle_tracks_for(film.media)
    return ProjectDocument(sample_project)


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    return doc.project.titles[0]


@pytest.fixture
def panel(doc: ProjectDocument, film: Title) -> TitlePanel:
    widget = TitlePanel()
    doc.titleChanged.connect(widget.on_title_changed)  # what the main window does
    widget.set_context(doc, film.id)
    return widget


def chapter_rows(panel: TitlePanel) -> list[tuple[str, str]]:
    table = panel.chapters.table
    rows = []
    for row in range(table.rowCount()):
        time_item, name_item = table.item(row, 0), table.item(row, 1)
        assert time_item is not None and name_item is not None
        rows.append((time_item.text(), name_item.text()))
    return rows


def audio_cell(panel: TitlePanel, row: int, column: int) -> str:
    item = panel.audio_tracks.table.item(row, column)
    assert item is not None
    return item.text()


# --------------------------------------------------------------------------- #
class TestOperations:
    def test_each_chapter_operation_is_one_undo_step(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        steps = doc.undo_stack.count()
        assert ops.add_chapter(doc, film.id, 300_000, "Quart") == 1
        assert [c.time_ms for c in film.chapters] == [0, 300_000, 600_000]
        assert ops.update_chapter(doc, film.id, 1, time_ms=900_000) == 2
        ops.delete_chapters(doc, film.id, [0])
        assert [c.time_ms for c in film.chapters] == [600_000, 900_000]
        assert doc.undo_stack.count() == steps + 3
        for _ in range(3):
            doc.undo_stack.undo()
        assert [c.time_ms for c in doc.require_title(film.id).chapters] == [0, 600_000]

    def test_refusals_push_nothing(self, doc: ProjectDocument, film: Title) -> None:
        steps = doc.undo_stack.count()
        with pytest.raises(ChapterError, match="commence déjà"):
            ops.add_chapter(doc, film.id, 600_000)
        with pytest.raises(ChapterError, match="au-delà de la fin"):
            ops.add_chapter(doc, film.id, 4_000_000)
        ops.update_chapter(doc, film.id, 0, name="Début")  # nothing changes: no step
        assert doc.undo_stack.count() == steps

    def test_auto_and_source_chapters(self, doc: ProjectDocument, film: Title) -> None:
        assert ops.auto_chapter_title(doc, film.id, 5) == 12  # one hour, every 5 min
        assert [c.name for c in film.chapters][:2] == ["Chapitre 1", "Chapitre 2"]
        assert ops.import_source_chapters(doc, film.id) == 2
        assert [(c.time_ms, c.name) for c in film.chapters] == [
            (0, "Ouverture"),
            (300_000, "Chapitre 2"),
        ]

    def test_auto_chapters_need_a_known_duration(self, doc: ProjectDocument) -> None:
        bonus = doc.project.titles[1]  # never analyzed
        with pytest.raises(ChapterError, match="Durée inconnue"):
            ops.auto_chapter_title(doc, bonus.id, 5)
        with pytest.raises(ChapterError, match="aucun chapitre"):
            ops.import_source_chapters(doc, bonus.id)

    def test_track_operations(self, doc: ProjectDocument, film: Title) -> None:
        ops.set_audio_track_enabled(doc, film.id, 2, False)
        with pytest.raises(TrackError):
            ops.set_audio_track_enabled(doc, film.id, 1, False)  # the last checked one
        ops.move_audio_track(doc, film.id, 2, -1)
        ops.set_audio_track_language(doc, film.id, 2, "ENG")
        assert [(t.stream_index, t.enabled, t.language) for t in film.audio_tracks] == [
            (2, False, "eng"),
            (1, True, "fre"),
        ]
        steps = doc.undo_stack.count()
        ops.move_audio_track(doc, film.id, 2, -1)  # already first: nothing
        ops.set_audio_track_language(doc, film.id, 2, "eng")  # unchanged: nothing
        assert doc.undo_stack.count() == steps

    def test_the_sound_of_a_track_is_one_undo_step_that_changes_only_that_track(
        self, doc: ProjectDocument, film: Title, language: None
    ) -> None:
        steps = doc.undo_stack.count()
        ops.set_audio_track_mode(doc, film.id, 2, AudioMode.KEEP)
        assert [(t.stream_index, t.audio_mode) for t in film.audio_tracks] == [
            (1, AudioMode.AUTO),
            (2, AudioMode.KEEP),
        ]
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Son de la piste audio"
        i18n.install("en")  # the text of the step is the language of the interface's
        ops.set_audio_track_mode(doc, film.id, 1, AudioMode.KEEP)
        assert doc.undo_stack.undoText() == "Sound of the audio track"
        doc.undo_stack.undo()
        doc.undo_stack.undo()
        assert [t.audio_mode for t in film.audio_tracks] == [AudioMode.AUTO, AudioMode.AUTO]
        doc.undo_stack.redo()
        assert [t.audio_mode for t in film.audio_tracks] == [AudioMode.AUTO, AudioMode.KEEP]

    def test_the_sound_of_a_track_never_changes_the_other_fields_of_the_track(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        before = [(t.stream_index, t.enabled, t.language, t.label) for t in film.audio_tracks]
        ops.set_audio_track_mode(doc, film.id, 1, AudioMode.KEEP)
        ops.set_audio_track_mode(doc, film.id, 1, AudioMode.AUTO)
        assert [
            (t.stream_index, t.enabled, t.language, t.label) for t in film.audio_tracks
        ] == before

    def test_the_sound_refusals_push_nothing(self, doc: ProjectDocument, film: Title) -> None:
        steps = doc.undo_stack.count()
        with pytest.raises(KeyError):
            ops.set_audio_track_mode(doc, film.id, 9, AudioMode.KEEP)  # no such stream
        with pytest.raises(ValueError, match="keep it"):
            ops.set_audio_track_mode(doc, film.id, 1, "keep it")  # type: ignore[arg-type]
        ops.set_audio_track_mode(doc, film.id, 1, AudioMode.AUTO)  # unchanged: no step
        assert doc.undo_stack.count() == steps
        assert [t.audio_mode for t in film.audio_tracks] == [AudioMode.AUTO, AudioMode.AUTO]


class TestChapterEditor:
    def test_table_lists_chapters_with_timecodes(self, panel: TitlePanel) -> None:
        assert chapter_rows(panel) == [("00:00:00.000", "Début"), ("00:10:00.000", "Milieu")]
        assert panel.chapters_box.title() == "Chapitres (2)"
        assert "durée de la vidéo : 01:00:00.000" in panel.chapters.info_label.text()

    def test_adding_at_a_typed_time(self, panel: TitlePanel, doc: ProjectDocument) -> None:
        editor = panel.chapters
        editor.time_input.setText("0:05:00,5")
        editor.add_button.click()
        assert chapter_rows(panel)[1] == ("00:05:00.500", "")
        assert editor.table.currentRow() == 1 and editor.time_input.text() == ""
        assert panel.chapters_box.title() == "Chapitres (3)"
        doc.undo_stack.undo()
        assert len(chapter_rows(panel)) == 2

    def test_adding_without_a_time_goes_after_the_last(self, panel: TitlePanel) -> None:
        panel.chapters.add_button.click()
        assert chapter_rows(panel)[-1][0] == "00:11:00.000"

    def test_bad_input_is_explained_and_changes_nothing(
        self, panel: TitlePanel, doc: ProjectDocument
    ) -> None:
        steps = doc.undo_stack.count()
        editor = panel.chapters
        editor.time_input.setText("demain")
        editor.add_button.click()
        assert "Timecode invalide" in editor.message_label.text()
        editor.time_input.setText("00:10:00")
        editor.add_button.click()
        assert "commence déjà à 00:10:00.000" in editor.message_label.text()
        assert doc.undo_stack.count() == steps

    def test_editing_a_time_cell_moves_the_chapter(
        self, panel: TitlePanel, qapp: QApplication
    ) -> None:
        item = panel.chapters.table.item(0, 0)
        assert item is not None
        item.setText("00:20:00.000")  # "Début" goes after "Milieu"
        qapp.processEvents()  # deferred rereading of the table
        assert chapter_rows(panel) == [("00:10:00.000", "Milieu"), ("00:20:00.000", "Début")]
        assert panel.chapters.table.currentRow() == 1

    def test_an_invalid_cell_is_reverted(self, panel: TitlePanel, qapp: QApplication) -> None:
        item = panel.chapters.table.item(1, 0)
        assert item is not None
        item.setText("99:99")
        qapp.processEvents()
        assert chapter_rows(panel)[1] == ("00:10:00.000", "Milieu")
        assert panel.chapters.message_label.text() == "Timecode hors limites : '99:99'"

    def test_renaming_in_the_table(
        self, panel: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        item = panel.chapters.table.item(1, 1)
        assert item is not None
        item.setText("Poursuite")
        qapp.processEvents()
        assert film.chapters[1].name == "Poursuite"

    def test_removing_selected_rows(self, panel: TitlePanel, film: Title) -> None:
        panel.chapters.table.selectRow(0)
        panel.chapters.remove_button.click()
        assert [c.name for c in film.chapters] == ["Milieu"]

    def test_automatic_and_source_chapters(self, panel: TitlePanel) -> None:
        editor = panel.chapters
        editor.interval_input.setValue(10)
        editor.auto_button.click()
        assert len(chapter_rows(panel)) == 6
        assert "6 chapitres créés" in editor.message_label.text()
        assert editor.import_button.isEnabled()
        editor.import_button.click()
        assert chapter_rows(panel) == [
            ("00:00:00.000", "Ouverture"),
            ("00:05:00.000", "Chapitre 2"),
        ]

    def test_unanalyzed_title_cannot_be_chaptered_automatically(
        self, panel: TitlePanel, doc: ProjectDocument
    ) -> None:
        panel.set_context(doc, doc.project.titles[1].id)  # the bonus, never analyzed
        assert not panel.chapters.auto_button.isEnabled()
        assert not panel.chapters.import_button.isEnabled()
        assert "analysez" in panel.chapters.auto_button.toolTip()

    def test_missing_start_chapter_is_announced(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.delete_chapters(doc, film.id, [0])
        assert "00:00:00.000 sera ajouté" in panel.chapters.info_label.text()

    def test_the_automatic_tools_are_folded_until_asked_for_and_stay_as_left(
        self, panel: TitlePanel, doc: ProjectDocument
    ) -> None:
        editor = panel.chapters
        tools = (editor.interval_input, editor.auto_button, editor.import_button)
        tools += (editor.method_combo, editor.gap_input, editor.sensitivity_combo)
        tools += (editor.detect_button,)
        header = editor.automatic.header
        assert header.text() == "Créer automatiquement" and not header.isChecked()
        assert not any(tool.isVisibleTo(editor) for tool in tools)
        # what they say is read without unfolding them
        assert editor.message_label not in tools and editor.info_label.isVisibleTo(editor)
        header.click()
        assert all(tool.isVisibleTo(editor) for tool in tools)
        panel.set_context(doc, doc.project.titles[1].id)  # another title: the fold stays
        assert all(tool.isVisibleTo(editor) for tool in tools)
        header.click()
        assert not any(tool.isVisibleTo(editor) for tool in tools)

    def test_its_fields_have_names_for_a_screen_reader(self, panel: TitlePanel) -> None:
        editor = panel.chapters
        assert accessible_name(editor.interval_input) == "Toutes les"
        assert accessible_name(editor.time_input) == "Instant"
        assert accessible_name(editor.table) == "Chapitres"
        assert accessible_name(panel.audio_tracks.table) == "Pistes audio"
        assert accessible_name(panel.subtitle_tracks.table) == "Sous-titres"


class TestTheExplanations:
    """What the lists need not say in sight is in the tooltip of the line that stays."""

    def test_each_keeps_the_essential_in_sight(self, panel: TitlePanel) -> None:
        said = {label.text(): label.toolTip() for label in panel.findChildren(QLabel)}
        popup = said["Expérimental : essayé sur très peu de platines."]
        assert "referme le menu" in popup
        audio = said["Seules les pistes cochées sont gravées, dans cet ordre."]
        assert "Choisir la piste audio n" in audio
        ((subtitles, more),) = [
            (text, tip) for text, tip in said.items() if text.startswith("Les pistes texte")
        ]
        assert subtitles.endswith("Seules les pistes cochées sont gravées, dans cet ordre.")
        assert "Choisir les sous-titres n" in more
        assert "Choisir les sous-titres n" not in subtitles


class TestWhatHasNothingToDo:
    """What a title cannot use yet gives its room up instead of staying greyed."""

    def test_choosing_a_video_stands_out_only_for_a_title_without_one(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title, qapp: QApplication
    ) -> None:
        button = panel.video_button
        assert button.property("variant") != "primary"
        button.ensurePolished()
        usual = button.font().weight()
        film.source_path = None
        doc.titleChanged.emit(film.id)
        assert button.property("variant") == "primary"
        assert button.font().weight() > usual  # the style sheet was applied again

    def test_the_analysis_buttons_wait_for_a_file(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        buttons = (panel.analyze_button, panel.report_button)
        assert all(button.isVisibleTo(panel) for button in buttons)
        film.source_path = None
        doc.titleChanged.emit(film.id)
        assert not any(button.isVisibleTo(panel) for button in buttons)
        assert not any(button.isEnabled() for button in buttons)
        assert panel.video_button.isVisibleTo(panel)

    def test_the_settings_of_a_track_wait_for_one_to_be_selected(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        box = panel.subtitle_track_box
        assert box.isVisibleTo(panel) and box.none_label.isVisibleTo(panel)
        assert not box.settings.isVisibleTo(panel)
        panel.subtitle_tracks.table.selectRow(0)
        assert box.settings.isVisibleTo(panel) and not box.none_label.isVisibleTo(panel)
        film.subtitle_tracks = []  # nothing to select: nothing to say either
        doc.titleChanged.emit(film.id)
        assert not box.isVisibleTo(panel)


class TestChapterFiles:
    def test_the_chapters_of_a_file_replace_those_of_the_title_in_one_step(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title, tmp_path: Path
    ) -> None:
        chosen = tmp_path / "chapters.txt"
        chosen.write_text(
            "CHAPTER01=00:00:00.000\nCHAPTER01NAME=Intro\nCHAPTER02=00:20:00.000\n"
            "CHAPTER02NAME=Suite\nCHAPTER03=02:00:00.000\n",
            encoding="utf-8",
        )
        editor = panel.chapters
        editor.choose_chapter_file = lambda: chosen
        before = chapter_rows(panel)
        steps = doc.undo_stack.count()
        editor.file_button.click()
        assert chapter_rows(panel) == [
            ("00:00:00.000", "Intro"),
            ("00:20:00.000", "Suite"),
        ]
        assert doc.undo_stack.count() == steps + 1
        assert editor.message_label.text() == (
            "2 chapitres importés du fichier — 1 laissé de côté : après la fin de la vidéo."
        )
        doc.undo_stack.undo()
        assert chapter_rows(panel) == before

    def test_the_same_chapters_again_push_nothing(
        self, panel: TitlePanel, doc: ProjectDocument, tmp_path: Path
    ) -> None:
        chosen = tmp_path / "chapters.txt"
        chosen.write_text("0:00 Début\n10:00 Milieu\n", encoding="utf-8")
        panel.chapters.choose_chapter_file = lambda: chosen
        steps = doc.undo_stack.count()
        panel.chapters.file_button.click()
        assert doc.undo_stack.count() == steps

    def test_a_file_that_is_not_read_changes_nothing(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title, tmp_path: Path
    ) -> None:
        chosen = tmp_path / "chapters.txt"
        chosen.write_text("0\n00:05:00.000\n", encoding="utf-8")
        panel.chapters.choose_chapter_file = lambda: chosen
        before, steps = chapter_rows(panel), doc.undo_stack.count()
        panel.chapters.file_button.click()
        assert "ligne 2" in panel.chapters.message_label.text()
        assert (chapter_rows(panel), doc.undo_stack.count()) == (before, steps)

    def test_a_refusal_is_scrolled_into_view(
        self, panel: TitlePanel, tmp_path: Path, qapp: QApplication
    ) -> None:
        chosen = tmp_path / "chapters.txt"
        chosen.write_text("0\n00:05:00.000\n", encoding="utf-8")
        editor = panel.chapters
        editor.choose_chapter_file = lambda: chosen
        editor.automatic.header.click()
        panel.resize(360, 500)
        panel.show()
        qapp.processEvents()
        # scrolled just until the button shows, at the bottom: the message is under the detection
        bar, view = panel.verticalScrollBar(), panel.viewport()
        button = editor.file_button
        bar.setValue(0)
        bar.setValue(button.mapTo(view, QPoint(0, button.height())).y() - view.height())
        button.click()
        for _ in range(3):
            qapp.processEvents()
        label = editor.message_label
        top = label.mapTo(view, QPoint(0, 0)).y()
        assert "ligne 2" in label.text()
        assert top >= 0 and top + label.height() <= view.height()
        panel.close()

    def test_a_cancelled_choice_changes_nothing(
        self, panel: TitlePanel, doc: ProjectDocument
    ) -> None:
        panel.chapters.choose_chapter_file = lambda: None
        steps = doc.undo_stack.count()
        panel.chapters.file_button.click()
        assert doc.undo_stack.count() == steps
        assert panel.chapters.message_label.text() == ""

    @pytest.mark.parametrize("cancelled", [False, True])
    def test_the_video_is_read_in_a_task_for_picture_numbers(
        self,
        cancelled: bool,
        panel: TitlePanel,
        doc: ProjectDocument,
        film: Title,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        delay = PictureDelay(picture_s=0.5, editor_s=0.0)
        monkeypatch.setattr(chapter_files, "probe_delay", lambda video: delay)
        tasks = []

        def run(parent: QWidget, text: str, task: Callable[[TaskContext], int]) -> int:
            tasks.append(text)
            if cancelled:
                raise OperationCancelled
            return run_task(parent, text, task)

        monkeypatch.setattr(chapter_editor, "run_task", run)
        chosen = tmp_path / "frames.txt"
        chosen.write_text("0\n25000\n", encoding="utf-8")
        panel.chapters.choose_chapter_file = lambda: chosen
        before, steps = chapter_rows(panel), doc.undo_stack.count()
        panel.chapters.file_button.click()
        assert len(tasks) == 1 and "demo.mkv" in tasks[0]
        if cancelled:
            assert (chapter_rows(panel), doc.undo_stack.count()) == (before, steps)
            assert panel.chapters.message_label.text() == ""
        else:
            assert doc.undo_stack.count() == steps + 1
            # picture 25000 at 23.976, and the half second before the first picture
            assert [time for time, _name in chapter_rows(panel)] == ["00:00:00.000", "00:17:23.208"]

    def test_a_title_left_while_the_file_was_chosen_is_not_changed(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title, tmp_path: Path
    ) -> None:
        chosen = tmp_path / "chapters.txt"
        chosen.write_text("0:30\n", encoding="utf-8")

        def choose() -> Path:
            panel.set_context(doc, doc.project.titles[1].id)
            return chosen

        panel.chapters.choose_chapter_file = choose
        steps = doc.undo_stack.count()
        panel.chapters.file_button.click()
        assert doc.undo_stack.count() == steps


class TestTracksAndPlayback:
    def test_identity_and_status(self, panel: TitlePanel) -> None:
        assert panel.name_edit.text() == "Film"
        assert panel.source_label.text() == "demo.mkv"
        assert panel.source_label.toolTip().replace("\\", "/") == "films/demo.mkv"
        assert panel.status_label.text() == "↻ à convertir · 01:00:00.000"  # because of the TrueHD

    def test_audio_table_says_what_each_track_becomes(self, panel: TitlePanel) -> None:
        assert panel.audio_tracks.table.rowCount() == 2
        assert audio_cell(panel, 0, 1) == "#1 · AC-3 5.1 · 448 kb/s · 48 kHz"  # language: apart
        assert audio_cell(panel, 0, 3) == "1 · copiée"
        assert audio_cell(panel, 1, 3) == "2 · AC-3 5.1"
        assert panel.subtitle_tracks.table.item(0, 1).text() == "#3 · PGS · fre"
        assert panel.subtitle_tracks.table.item(0, 3).text() == "1 · copiée"

    def test_unchecking_renumbers_and_the_last_track_stays_checked(
        self, panel: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        first = panel.audio_tracks.table.item(0, 0)
        assert first is not None
        first.setCheckState(Qt.CheckState.Unchecked)
        qapp.processEvents()
        assert audio_cell(panel, 0, 3) == "—" and audio_cell(panel, 1, 3) == "1 · AC-3 5.1"
        second = panel.audio_tracks.table.item(1, 0)
        assert second is not None
        second.setCheckState(Qt.CheckState.Unchecked)
        qapp.processEvents()
        assert [t.enabled for t in film.audio_tracks] == [False, True]
        assert "Au moins une piste" in panel.audio_tracks.message.text()
        restored = panel.audio_tracks.table.item(1, 0)
        assert restored is not None and restored.checkState() == Qt.CheckState.Checked

    def test_reordering_with_the_arrows(self, panel: TitlePanel, film: Title) -> None:
        tracks = panel.audio_tracks
        assert not tracks.up_button.isEnabled()
        tracks.table.selectRow(1)
        assert tracks.up_button.isEnabled() and not tracks.down_button.isEnabled()
        tracks.up_button.click()
        assert [t.stream_index for t in film.audio_tracks] == [2, 1]
        assert audio_cell(panel, 0, 3) == "1 · AC-3 5.1"
        assert tracks.table.currentRow() == 0  # the track follows the selection

    def test_language_edits(self, panel: TitlePanel, film: Title, qapp: QApplication) -> None:
        item = panel.audio_tracks.table.item(1, 2)
        assert item is not None
        item.setText("français")
        qapp.processEvents()
        assert "trois lettres" in panel.audio_tracks.message.text()
        assert audio_cell(panel, 1, 2) == "eng"
        item = panel.audio_tracks.table.item(1, 2)
        assert item is not None
        item.setText("GER")
        qapp.processEvents()
        assert film.audio_tracks[1].language == "ger" and panel.audio_tracks.message.text() == ""

    def test_the_tracks_beyond_what_a_title_holds_are_ignored(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        assert film.media is not None
        film.media.audio = [
            AudioStreamInfo(index=index, codec="ac3") for index in range(1, MAX_AUDIO_TRACKS + 2)
        ]
        film.audio_tracks = media_import.audio_tracks_for(film.media)
        film.subtitle_tracks = [
            SubtitleTrack(path=Path(f"{number}.srt")) for number in range(MAX_SUBTITLE_TRACKS + 1)
        ]
        panel = TitlePanel()
        panel.set_context(doc, film.id)
        assert audio_cell(panel, MAX_AUDIO_TRACKS - 1, 3).startswith(f"{MAX_AUDIO_TRACKS} · ")
        assert audio_cell(panel, MAX_AUDIO_TRACKS, 3) == "ignorée"
        # its sound cannot be chosen either: it is not burned
        panel.audio_tracks.table.selectRow(MAX_AUDIO_TRACKS)
        assert not panel.audio_mode_box.combo.isEnabled()
        panel.audio_tracks.table.selectRow(MAX_AUDIO_TRACKS - 1)
        assert panel.audio_mode_box.combo.isEnabled()
        cells = [panel.subtitle_tracks.table.item(row, 3) for row in (31, 32)]
        last, beyond = (cell.text() for cell in cells if cell is not None)
        assert last.startswith(f"{MAX_SUBTITLE_TRACKS} · ") and beyond == "ignorée"

    def test_renaming_merges_keystrokes(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        steps = doc.undo_stack.count()
        panel.name_edit.textEdited.emit("Le")
        panel.name_edit.textEdited.emit("Le film")
        assert film.name == "Le film" and doc.undo_stack.count() == steps + 1

    def test_end_of_title_choices(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        labels = [panel.end_combo.itemText(i) for i in range(panel.end_combo.count())]
        assert labels == [
            "Retour au menu principal",
            "Menu « Menu principal »",
            "Menu « Chapitres »",
            "Lire « Bonus »",
            "Arrêter la lecture",
        ]
        assert panel.end_combo.currentIndex() == 0
        panel.end_combo.activated.emit(3)
        assert film.end_action == Action(
            kind=ActionKind.JUMP_TITLE, title_id=doc.project.titles[1].id
        )

    def test_an_unusual_end_action_is_shown_not_lost(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        film.end_action = Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)
        panel.refresh()
        assert panel.end_combo.currentText() == "Lire « Film » au chapitre 2"

    def test_video_handling(self, panel: TitlePanel, film: Title) -> None:
        panel.encoding_combo.activated.emit(1)
        assert film.encoding is EncodingMode.TRANSCODE
        assert panel.encoding_combo.itemText(2) == "Copier sans ré-encoder (expérimental)"
        panel.encoding_combo.activated.emit(2)
        assert film.encoding is EncodingMode.REMUX

    def test_unanalyzed_title_explains_why_there_are_no_tracks(
        self, panel: TitlePanel, doc: ProjectDocument
    ) -> None:
        panel.set_context(doc, doc.project.titles[1].id)
        assert panel.audio_tracks.table.rowCount() == 0
        assert "analysez la vidéo" in panel.audio_tracks.message.text()
        assert panel.status_label.text() == "? non analysé"

    def test_buttons_ask_for_analysis_and_report(self, panel: TitlePanel, film: Title) -> None:
        asked: list[tuple[str, str]] = []
        panel.analyzeRequested.connect(lambda tid: asked.append(("analyse", tid)))
        panel.reportRequested.connect(lambda tid: asked.append(("rapport", tid)))
        panel.analyze_button.click()
        panel.report_button.click()
        assert asked == [("analyse", film.id), ("rapport", film.id)]

    def test_outside_changes_are_reflected(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.add_chapter(doc, film.id, 1_200_000)
        assert len(chapter_rows(panel)) == 3
        doc.undo_stack.undo()
        assert len(chapter_rows(panel)) == 2

    def test_empty_panel(self, qapp: QApplication) -> None:
        panel = TitlePanel()
        assert panel.title_id is None and not panel.content.isVisibleTo(panel)


# --------------------------------------------------------------------------- #
class TestSoundOfTheTrack:
    """The list under the audio tracks: what the disc does with the sound of the track selected."""

    @pytest.fixture
    def sounds(self, panel: TitlePanel, film: Title) -> TitlePanel:
        """The film has a DTS 5.1, a mono FLAC (that the disc cannot keep) and a TrueHD 5.1."""
        assert film.media is not None
        film.media.audio = [
            AudioStreamInfo(
                index=1, codec="dts", channels=6, bit_rate=1_509_000, language="fre", profile="DTS"
            ),
            AudioStreamInfo(
                index=2,
                codec="flac",
                channels=1,
                language="eng",
                bit_depth=16,
                channel_layout="mono",
            ),
            AudioStreamInfo(
                index=3,
                codec="truehd",
                channels=6,
                language="ger",
                bit_depth=24,
                channel_layout="5.1(side)",
            ),
        ]
        film.audio_tracks = media_import.audio_tracks_for(film.media)
        panel.refresh()
        return panel

    def test_no_track_selected_the_list_is_disabled(self, sounds: TitlePanel) -> None:
        box = sounds.audio_mode_box
        assert sounds.audio_tracks.selected_row() is None
        assert not box.combo.isEnabled() and box.reason.isHidden()
        sounds.audio_tracks.table.selectRow(0)
        assert box.combo.isEnabled()
        assert box.combo.value_at(box.combo.currentIndex()) is AudioMode.AUTO

    def test_a_track_that_is_not_burned_cannot_be_given_a_sound(
        self, sounds: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        sounds.audio_tracks.table.selectRow(1)
        assert sounds.audio_mode_box.combo.isEnabled()
        item = sounds.audio_tracks.table.item(1, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Unchecked)
        qapp.processEvents()
        assert not film.audio_tracks[1].enabled
        assert sounds.audio_tracks.selected_row() == 1  # still the track selected
        assert not sounds.audio_mode_box.combo.isEnabled()

    def test_the_default_texts_are_what_they_were(self, sounds: TitlePanel) -> None:
        assert [audio_cell(sounds, row, 3) for row in range(3)] == [
            "1 · AC-3 5.1",
            "2 · AC-3 stéréo",
            "3 · AC-3 5.1",
        ]
        item = sounds.audio_tracks.table.item(0, 3)
        assert item is not None and item.toolTip() == "Piste 1 du disque : encodée en AC-3 5.1"

    def test_keeping_a_dts_track_copies_it_in_one_undo_step(
        self,
        sounds: TitlePanel,
        film: Title,
        doc: ProjectDocument,
        choose_sound: Callable[[TitlePanel, AudioMode], None],
    ) -> None:
        sounds.audio_tracks.table.selectRow(0)
        steps = doc.undo_stack.count()
        choose_sound(sounds, AudioMode.KEEP)
        assert [t.audio_mode for t in film.audio_tracks] == [
            AudioMode.KEEP,
            AudioMode.AUTO,
            AudioMode.AUTO,
        ]
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Son de la piste audio"
        assert audio_cell(sounds, 0, 3) == "1 · DTS"
        item = sounds.audio_tracks.table.item(0, 3)
        assert item is not None
        assert item.toolTip() == "Piste 1 du disque : copiée telle quelle en DTS 5.1 (expérimental)"
        assert sounds.audio_tracks.selected_row() == 0  # the track stays selected
        box = sounds.audio_mode_box
        assert box.combo.value_at(box.combo.currentIndex()) is AudioMode.KEEP
        assert box.reason.isHidden()  # it can be kept: nothing to explain
        doc.undo_stack.undo()
        assert film.audio_tracks[0].audio_mode is AudioMode.AUTO
        assert audio_cell(sounds, 0, 3) == "1 · AC-3 5.1"
        assert box.combo.value_at(box.combo.currentIndex()) is AudioMode.AUTO
        doc.undo_stack.redo()
        assert audio_cell(sounds, 0, 3) == "1 · DTS"

    def test_keeping_a_truehd_track_copies_it_with_an_ac3_core(
        self,
        sounds: TitlePanel,
        choose_sound: Callable[[TitlePanel, AudioMode], None],
    ) -> None:
        sounds.audio_tracks.table.selectRow(2)
        choose_sound(sounds, AudioMode.KEEP)
        assert audio_cell(sounds, 2, 3) == "3 · TrueHD"
        item = sounds.audio_tracks.table.item(2, 3)
        assert item is not None
        assert item.toolTip() == (
            "Piste 3 du disque : copiée telle quelle en TrueHD 5.1 (expérimental), avec un cœur "
            "AC-3 5.1 pour les platines et les amplis qui ne lisent pas le TrueHD"
        )
        assert sounds.audio_mode_box.reason.isHidden()  # it can be kept: nothing to explain

    def test_keeping_a_lossless_track_writes_it_as_lpcm(
        self,
        sounds: TitlePanel,
        film: Title,
        choose_sound: Callable[[TitlePanel, AudioMode], None],
    ) -> None:
        assert film.media is not None
        film.media.audio[2] = dataclasses.replace(film.media.audio[2], codec="flac")
        sounds.refresh()
        sounds.audio_tracks.table.selectRow(2)
        choose_sound(sounds, AudioMode.KEEP)
        assert audio_cell(sounds, 2, 3) == "3 · LPCM 5.1"
        item = sounds.audio_tracks.table.item(2, 3)
        assert item is not None and "(expérimental)" in item.toolTip()
        assert "le son d'origine est gardé en LPCM 5.1 24 bits 48 kHz" in item.toolTip()
        assert [t.audio_mode for t in film.audio_tracks] == [
            AudioMode.AUTO,
            AudioMode.AUTO,
            AudioMode.KEEP,
        ]

    def test_a_sound_that_cannot_be_kept_says_why_and_is_converted(
        self,
        sounds: TitlePanel,
        film: Title,
        doc: ProjectDocument,
        choose_sound: Callable[[TitlePanel, AudioMode], None],
    ) -> None:
        sounds.audio_tracks.table.selectRow(1)
        choose_sound(sounds, AudioMode.KEEP)
        assert film.audio_tracks[1].audio_mode is AudioMode.KEEP  # the wish is kept, as said
        assert audio_cell(sounds, 1, 3) == "2 · AC-3 stéréo"
        reason = sounds.audio_mode_box.reason
        assert not reason.isHidden()
        assert reason.text() == (
            "Le son d'origine ne peut pas être gardé (piste mono : le disque la déclarerait en "
            "stéréo) : la piste sera convertie en AC-3 stéréo."
        )
        item = sounds.audio_tracks.table.item(1, 3)
        assert item is not None
        assert item.toolTip().endswith(
            " — le son d'origine ne peut pas être gardé : piste mono : le disque la déclarerait "
            "en stéréo"
        )
        sounds.audio_tracks.table.selectRow(0)  # another track: its list, with nothing to say
        assert reason.isHidden()
        sounds.audio_tracks.table.selectRow(1)
        assert not reason.isHidden()
        doc.undo_stack.undo()
        assert reason.isHidden() and film.audio_tracks[1].audio_mode is AudioMode.AUTO

    def test_choosing_what_is_already_chosen_pushes_nothing(
        self,
        sounds: TitlePanel,
        doc: ProjectDocument,
        choose_sound: Callable[[TitlePanel, AudioMode], None],
    ) -> None:
        sounds.audio_tracks.table.selectRow(0)
        steps = doc.undo_stack.count()
        choose_sound(sounds, AudioMode.AUTO)
        assert doc.undo_stack.count() == steps

    def test_showing_the_panel_again_pushes_nothing(
        self,
        sounds: TitlePanel,
        doc: ProjectDocument,
        choose_sound: Callable[[TitlePanel, AudioMode], None],
    ) -> None:
        sounds.audio_tracks.table.selectRow(0)
        choose_sound(sounds, AudioMode.KEEP)
        steps = doc.undo_stack.count()
        sounds.refresh()
        sounds.audio_tracks.table.selectRow(1)
        sounds.audio_tracks.table.selectRow(0)
        assert doc.undo_stack.count() == steps

    def test_the_choice_follows_the_track_that_is_moved(
        self,
        sounds: TitlePanel,
        film: Title,
        choose_sound: Callable[[TitlePanel, AudioMode], None],
    ) -> None:
        sounds.audio_tracks.table.selectRow(0)
        choose_sound(sounds, AudioMode.KEEP)
        sounds.audio_tracks.down_button.click()
        assert [t.stream_index for t in film.audio_tracks] == [2, 1, 3]
        assert sounds.audio_tracks.selected_row() == 1
        assert audio_cell(sounds, 1, 3) == "2 · DTS"
        box = sounds.audio_mode_box
        assert box.combo.value_at(box.combo.currentIndex()) is AudioMode.KEEP

    def test_an_outside_change_is_shown_in_the_list(
        self, sounds: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        sounds.audio_tracks.table.selectRow(2)
        ops.set_audio_track_mode(doc, film.id, 3, AudioMode.KEEP)  # a redo, the Android editor…
        box = sounds.audio_mode_box
        assert box.combo.value_at(box.combo.currentIndex()) is AudioMode.KEEP
        assert audio_cell(sounds, 2, 3) == "3 · TrueHD"

    def test_a_track_of_an_unknown_file_keeps_its_wish_without_a_refusal(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.media = None  # the file is not known: its tracks stay, with their wishes
        film.audio_tracks[0].audio_mode = AudioMode.KEEP
        panel.refresh()
        panel.audio_tracks.table.selectRow(0)
        box = panel.audio_mode_box
        assert box.combo.isEnabled()
        assert box.combo.value_at(box.combo.currentIndex()) is AudioMode.KEEP


class TestWhenTheVolumeIsNormalized:
    """With the volume of the disc set, an AC-3 sound that would be copied is encoded again: the
    "On the disc" column says so, and says that a sound that is kept is left as it is.
    """

    @pytest.fixture
    def sounds(self, doc: ProjectDocument, film: Title, panel: TitlePanel) -> TitlePanel:
        """An AC-3 5.1 that is copied, a DTS 5.1 that is kept, and a stereo AAC (encoded)."""
        assert film.media is not None
        film.media.audio = [
            AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000, language="fre"),
            AudioStreamInfo(
                index=2, codec="dts", channels=6, bit_rate=1_509_000, language="eng", profile="DTS"
            ),
            AudioStreamInfo(index=3, codec="aac", channels=2, bit_rate=128_000, language="ger"),
        ]
        film.audio_tracks = media_import.audio_tracks_for(film.media)
        film.audio_tracks[1].audio_mode = AudioMode.KEEP
        doc.projectChanged.connect(panel.on_project_changed)  # what the main window does
        panel.refresh()
        return panel

    @staticmethod
    def normalize(doc: ProjectDocument, value: bool) -> None:
        doc.undo_stack.push(
            SetFieldCommand.for_project(doc, "disc.normalize_loudness", value, "Volume")
        )

    def cells(self, panel: TitlePanel) -> list[str]:
        return [audio_cell(panel, row, 3) for row in range(3)]

    def tips(self, panel: TitlePanel) -> list[str]:
        items = [panel.audio_tracks.table.item(row, 3) for row in range(3)]
        return [item.toolTip() for item in items if item is not None]

    def test_it_is_as_it_was_when_the_volume_is_not_set(self, sounds: TitlePanel) -> None:
        assert self.cells(sounds) == ["1 · copiée", "2 · DTS", "3 · AC-3 stéréo"]
        assert "pas touchée" not in "".join(self.tips(sounds))
        assert "ré-encod" not in "".join(self.tips(sounds))

    def test_a_copied_ac3_is_said_to_be_encoded_again_and_nothing_else_changes(
        self, doc: ProjectDocument, sounds: TitlePanel
    ) -> None:
        self.normalize(doc, True)
        assert self.cells(sounds) == ["1 · AC-3 5.1", "2 · DTS", "3 · AC-3 stéréo"]
        again, kept, encoded = self.tips(sounds)
        assert again == (
            "Piste 1 du disque : ce son AC-3 serait copié ; pour en régler le volume, il est "
            "ré-encodé en AC-3 5.1, avec une petite perte"
        )
        assert kept.endswith(
            " — gardée telle quelle, elle n'est pas touchée par la normalisation du volume"
        )
        assert encoded == "Piste 3 du disque : encodée en AC-3 stéréo"  # normalized as it is

    def test_it_follows_an_undo_and_a_redo(self, doc: ProjectDocument, sounds: TitlePanel) -> None:
        self.normalize(doc, True)
        doc.undo_stack.undo()
        assert self.cells(sounds)[0] == "1 · copiée"
        assert "ré-encod" not in "".join(self.tips(sounds))
        doc.undo_stack.redo()
        assert self.cells(sounds)[0] == "1 · AC-3 5.1"

    def test_a_sound_that_the_user_keeps_is_never_said_to_be_encoded_again(
        self, doc: ProjectDocument, film: Title, sounds: TitlePanel
    ) -> None:
        film.audio_tracks[0].audio_mode = AudioMode.KEEP
        self.normalize(doc, True)
        assert self.cells(sounds)[0] == "1 · copiée"
        assert self.tips(sounds)[0].endswith("n'est pas touchée par la normalisation du volume")

    @pytest.mark.parametrize("name", ["en", "de", "es", "it"])
    def test_the_tips_are_in_the_language_of_the_interface(
        self, doc: ProjectDocument, sounds: TitlePanel, language: None, name: str
    ) -> None:
        i18n.install(name)
        self.normalize(doc, True)
        sounds.refresh()
        assert self.cells(sounds)[0] == "1 · AC-3 5.1"  # what every encoded 5.1 track says
        again, kept, encoded = self.tips(sounds)
        assert again == tr(
            "Piste {number} du disque : ce son AC-3 serait copié ; pour en régler le volume, il "
            "est ré-encodé en {sound}, avec une petite perte"
        ).format(number=1, sound="AC-3 5.1")
        assert kept.endswith(
            " — " + tr("gardée telle quelle, elle n'est pas touchée par la normalisation du volume")
        )
        for tip in (again, kept, encoded):
            assert not re.search(r"[çâêîôûëïÿœæ]|\{|\}| :", tip)

    @pytest.mark.parametrize("name", i18n.available_languages())
    def test_the_cell_leaves_the_track_column_of_the_narrowest_panel_as_it_was(
        self,
        qapp: QApplication,
        doc: ProjectDocument,
        sounds: TitlePanel,
        language: None,
        name: str,
    ) -> None:
        """What an encoded track says in the "On the disc" column, "AC-3 5.1": the same as in any
        other track of the table, so the column never takes more room than it did.
        """
        i18n.install(name)
        sounds.resize(sounds.minimumWidth(), 1200)
        sounds.show()
        qapp.processEvents()
        table = sounds.audio_tracks.table
        before = [table.columnWidth(column) for column in range(4)]
        self.normalize(doc, True)
        qapp.processEvents()
        margin = table.fontMetrics().horizontalAdvance("0")
        assert not table.horizontalScrollBar().isVisible()
        assert table.columnWidth(1) >= before[1] - margin
        assert table.columnWidth(3) <= before[3] + margin
        assert sounds.width() == sounds.minimumWidth()
        sounds.close()


class TestTheNarrowestPanel:
    """At the narrowest width of the panel (310 px) the audio table has little room: what a kept
    sound says in the "On the disc" column must not squeeze the "Track" column, nor make the table
    scroll sideways. Measured with the metrics of the widgets, in each language.
    """

    @pytest.fixture
    def film_with_sounds(self, film: Title) -> Title:
        """An AC-3 5.1 (copied), a DTS-HD MA 7.1, a stereo FLAC and a TrueHD 5.1 at 96 kHz: the
        last three can be kept, and say the most of what the disc makes of them.
        """
        assert film.media is not None
        film.media.audio = [
            AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000, language="fre"),
            AudioStreamInfo(
                index=2,
                codec="dts",
                channels=8,
                sample_rate=96_000,
                bit_rate=4_000_000,
                language="eng",
                profile="DTS-HD MA",
            ),
            AudioStreamInfo(
                index=3,
                codec="flac",
                channels=2,
                language="ger",
                bit_depth=24,
                channel_layout="stereo",
            ),
            AudioStreamInfo(
                index=4,
                codec="truehd",
                channels=6,
                sample_rate=96_000,
                language="spa",
                bit_depth=24,
                channel_layout="5.1(side)",
            ),
        ]
        film.audio_tracks = media_import.audio_tracks_for(film.media)
        return film

    @pytest.fixture
    def shown(
        self, qapp: QApplication, doc: ProjectDocument
    ) -> Iterator[Callable[..., TitlePanel]]:
        """Makes the panel of a title, at its narrowest, shown."""
        made: list[TitlePanel] = []

        def make(title: Title) -> TitlePanel:
            widget = TitlePanel()
            made.append(widget)
            doc.titleChanged.connect(widget.on_title_changed)
            widget.set_context(doc, title.id)
            widget.resize(widget.minimumWidth(), 1200)
            widget.show()
            qapp.processEvents()
            return widget

        yield make
        for widget in made:
            widget.close()

    @pytest.mark.parametrize("name", i18n.available_languages())
    def test_kept_sounds_neither_squeeze_the_track_column_nor_make_the_table_scroll(
        self,
        film_with_sounds: Title,
        shown: Callable[..., TitlePanel],
        qapp: QApplication,
        language: None,
        name: str,
    ) -> None:
        i18n.install(name)
        automatic = shown(film_with_sounds)
        for track in film_with_sounds.audio_tracks[1:]:
            track.audio_mode = AudioMode.KEEP
        kept = shown(film_with_sounds)
        assert kept.width() == automatic.width() == kept.minimumWidth()
        before, after = automatic.audio_tracks.table, kept.audio_tracks.table
        assert [audio_cell(kept, row, 3)[4:] for row in (1, 2, 3)] != [
            audio_cell(automatic, row, 3)[4:] for row in (1, 2, 3)
        ]  # the sounds are kept: the column says so
        assert not before.horizontalScrollBar().isVisible()
        assert not after.horizontalScrollBar().isVisible()
        metrics = after.fontMetrics()
        margin = metrics.horizontalAdvance("000")  # a margin of error that follows the font

        def longest(panel: TitlePanel) -> int:
            return max(metrics.horizontalAdvance(audio_cell(panel, row, 3)) for row in range(4))

        assert longest(kept) <= longest(automatic) + margin  # the texts of the column are short
        assert after.columnWidth(1) >= before.columnWidth(1) - margin  # "Track" keeps its room
        assert after.columnWidth(1) >= after.horizontalHeader().minimumSectionSize()
        for row, said in ((1, ("DTS-HD MA 7.1",)), (3, ("TrueHD 5.1", "AC-3"))):
            item = after.item(row, 3)  # what the cell leaves out is in its tooltip
            assert item is not None and all(text in item.toolTip() for text in said)


class TestTheScrollBarOfThePanel:
    """The bar narrows the track tables when it comes: their rows are then as tall or taller.
    Where "Disc" gave its room to a name only once the bar was there, the rows got shorter, the
    bar left, came back with the long rows, and the panel was laid out again without end.
    """

    @pytest.fixture
    def shown(self, qapp: QApplication, doc: ProjectDocument, film: Title) -> Iterator[TitlePanel]:
        assert film.media is not None
        film.media.audio = [
            AudioStreamInfo(index=1, codec="aac", channels=6, bit_rate=384_000, language="fre"),
            AudioStreamInfo(index=2, codec="aac", channels=2, bit_rate=160_000, language="fre"),
        ]
        film.audio_tracks = media_import.audio_tracks_for(film.media)
        widget = TitlePanel()
        widget.set_context(doc, film.id)
        widget.show()
        yield widget
        widget.close()

    def test_the_rows_are_never_shorter_beside_it(
        self, shown: TitlePanel, qapp: QApplication
    ) -> None:
        table, bar = shown.audio_tracks.table, shown.verticalScrollBar()

        def rows(width: int, height: int) -> int:
            shown.resize(width, height)
            for _ in range(10):
                qapp.processEvents()
            return sum(table.rowHeight(row) for row in range(table.rowCount()))

        for width in range(shown.minimumWidth(), 420, 2):
            without = rows(width, 6000)
            assert not bar.isVisible()
            beside = rows(width, 300)
            assert bar.isVisible()
            assert beside >= without, width


class TestALongFileName:
    """The name of a file is often one long word, which no line can break: the row "File" asked
    for all of its width, the panel scrolled sideways and the ends of its fields were out of view.
    """

    #: As the files of a series are often named.
    NAME = "Vacances.En.Bretagne.2026.Episode.03.Le.Phare.1080p.BluRay.x265.10bit.DTS.mkv"

    @pytest.fixture
    def shown(
        self, doc: ProjectDocument, film: Title, qapp: QApplication
    ) -> Iterator[Callable[[str], TitlePanel]]:
        """Shows a panel, 320 px wide, on a title whose file has the name given."""
        panels: list[TitlePanel] = []

        def show(name: str) -> TitlePanel:
            film.source_path = Path("films") / name
            panel = TitlePanel()
            panels.append(panel)
            panel.set_context(doc, film.id)
            panel.resize(320, 700)
            panel.show()
            qapp.processEvents()
            return panel

        yield show
        for panel in panels:
            panel.close()

    @pytest.mark.parametrize("name", [NAME, "V" * 90 + ".mkv"], ids=["with dots", "letters only"])
    def test_it_wraps_and_the_panel_does_not_scroll_sideways(
        self, shown: Callable[[str], TitlePanel], name: str
    ) -> None:
        # with a large font, the rest of the panel asks for a few pixels more by itself
        alone = shown("Film.mkv").horizontalScrollBar().maximum()
        panel = shown(name)
        assert panel.horizontalScrollBar().maximum() == alone
        label = panel.source_label
        assert label.text() == name
        assert label.height() >= label.heightForWidth(label.width())  # every line of it is there
        assert label.height() >= 2 * label.fontMetrics().height()

    def test_it_is_copied_as_it_is_written(
        self, shown: Callable[[str], TitlePanel], offscreen_clipboard: QClipboard
    ) -> None:
        label = shown(self.NAME).source_label
        QTest.mouseClick(label, Qt.MouseButton.LeftButton)
        QTest.keyClick(label, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(label, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        assert offscreen_clipboard.text() == self.NAME

    def test_one_that_looks_like_markup_is_shown_as_it_is_written(
        self, shown: Callable[[str], TitlePanel]
    ) -> None:
        label = shown("<i>Film.mkv").source_label  # a name that Linux and macOS accept
        QTest.keyClick(label, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        assert label.selectedText() == "<i>Film.mkv"


class TestWindow:
    @pytest.fixture
    def window(self, qapp: QApplication, doc: ProjectDocument) -> MainWindow:
        win = MainWindow(doc, restore_state=False)
        win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        win.resize(1400, 850)
        win.show()
        qapp.processEvents()
        return win

    def test_selecting_a_title_in_the_tree_shows_its_panel(
        self, window: MainWindow, film: Title
    ) -> None:
        window._tree.select_title(film.id)
        assert window._title_panel.title_id == film.id
        assert window._title_panel.isVisible()  # the "Title" tab came to the front

    def test_tree_selection_survives_a_rebuild(
        self, window: MainWindow, doc: ProjectDocument, film: Title
    ) -> None:
        window._tree.select_title(film.id)
        videos = window._tree.video_list
        before = videos.currentItem()
        assert before is not None and "3 chapitres" not in before.data(sidebar._DETAIL)
        ops.add_chapter(doc, film.id, 1_200_000)  # the list is rebuilt
        current = videos.currentItem()
        assert current is not None and "3 chapitres" in current.data(sidebar._DETAIL)
        assert current.data(Qt.ItemDataRole.UserRole) == film.id

    def test_the_panel_dragged_to_its_narrowest_is_not_cut_off(
        self, window: MainWindow, film: Title
    ) -> None:
        """The splitter does not take the panel on the right under what its pages need: their
        right side, scroll bar included, stays in sight.
        """
        window.show_title(film.id)
        window._splitter.setSizes([300, window.width(), 0])  # as far as it lets itself be
        QApplication.processEvents()
        pane = window._format_pane
        assert window._title_panel.width() <= pane.width()
        pane.show_page(PROPERTIES)
        QApplication.processEvents()
        assert window._props.width() <= pane.width()

    @pytest.mark.parametrize(
        ("language_name", "width"),
        [("de", 1280), ("it", 1280), ("fr", 1280), ("fr", 1920), ("en", 1920)],
    )
    def test_the_settings_of_a_subtitle_track_have_the_room_of_their_sentences(
        self,
        qapp: QApplication,
        sample_project: Project,
        language: None,
        language_name: str,
        width: int,
        tmp_path: Path,
    ) -> None:
        """A copied or converted track says so in a sentence that wraps: the box under the table
        takes the height of all its lines, nothing in it is drawn over anything else, and the
        explanation under it stays under it, as the sentences get shorter too.
        """
        assert i18n.install(language_name) == language_name
        film = analysed_film(
            sample_project,
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="dvd_subtitle", language="fre"),
        )
        film.subtitle_tracks = [
            SubtitleTrack(path=written_srt(tmp_path), language="fre"),
            *media_import.subtitle_tracks_for(film.media),
        ]
        window = MainWindow(ProjectDocument(sample_project), restore_state=False)
        window.resize(width, 800)
        window.show()
        qapp.processEvents()
        window.show_title(film.id)
        qapp.processEvents()
        panel = window._title_panel
        table = panel.subtitle_tracks.table
        box = panel.subtitle_track_box
        form = box.parentWidget().layout()
        assert isinstance(form, QFormLayout)
        place_of_box = form.getWidgetPosition(box)[0]
        explanation = form.itemAt(place_of_box + 1, QFormLayout.ItemRole.SpanningRole).widget()
        for row in (1, 2, 1, 0):  # PGS, DVD, PGS again, then SRT: the box shrinks back
            panel.ensureWidgetVisible(table)
            place = table.visualRect(table.model().index(row, 1)).center()
            QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=place)
            for _ in range(6):
                qapp.processEvents()
            assert panel.subtitle_tracks.selected_row() == row
            assert box.height() >= box.heightForWidth(box.width()), row
            assert explanation.y() >= box.y() + box.height(), row
            shown = [
                child
                for child in box.settings.children()
                if isinstance(child, QWidget) and child.isVisible()
            ]
            for one, other in itertools.combinations(shown, 2):
                assert not one.geometry().intersects(other.geometry()), (row, one, other)

    @pytest.mark.parametrize("language_name", ["de", "it", "fr"])
    def test_why_the_sound_is_not_kept_has_the_room_of_its_sentence(
        self,
        qapp: QApplication,
        sample_project: Project,
        language: None,
        language_name: str,
    ) -> None:
        """A track with nothing to say, then one whose original sound cannot be kept: the box
        under the table takes the height of the whole sentence.
        """
        assert i18n.install(language_name) == language_name
        film = sample_project.titles[0]
        film.media = film_media()
        film.media.audio[1] = AudioStreamInfo(index=2, codec="flac", channels=2, language="eng")
        film.audio_tracks = media_import.audio_tracks_for(film.media)
        film.audio_tracks[1].audio_mode = AudioMode.KEEP
        window = MainWindow(ProjectDocument(sample_project), restore_state=False)
        window.resize(1280, 800)
        window.show()
        qapp.processEvents()
        window.show_title(film.id)
        qapp.processEvents()
        panel = window._title_panel
        table = panel.audio_tracks.table
        box = panel.audio_mode_box
        for row in (0, 1, 0, 1):
            panel.ensureWidgetVisible(table)
            place = table.visualRect(table.model().index(row, 1)).center()
            QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=place)
            for _ in range(6):
                qapp.processEvents()
            assert panel.audio_tracks.selected_row() == row
            assert box.reason.isVisible() == (row == 1)
            assert box.height() >= box.layout().totalHeightForWidth(box.width()), row
            assert box.reason.height() >= box.reason.heightForWidth(box.reason.width()), row

    def test_removing_the_shown_title_clears_the_panel(
        self, window: MainWindow, doc: ProjectDocument, film: Title
    ) -> None:
        window.show_title(film.id)
        ops.delete_title(doc, film.id)
        assert window._title_panel.title_id is None

    def test_panel_buttons_reach_the_window(
        self, window: MainWindow, film: Title, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        shown: list[str] = []
        window.show_information = lambda title, text: shown.append(title)
        window.show_title(film.id)
        window._title_panel.report_button.click()
        assert shown == ["Analyse de « Film »"]
        monkeypatch.setattr(media_import, "probe_media", lambda path: film_media(path))
        window._title_panel.analyze_button.click()
        assert "analysé" in window.statusBar().currentMessage()


@pytest.mark.parametrize("label", ["", "Commentaire du réalisateur et du compositeur"])
def test_the_tooltip_of_a_sound_has_its_whole_name(
    doc: ProjectDocument, film: Title, label: str
) -> None:
    """A row cuts its name after three lines: the tooltip had only the title of the track, not the
    codec, the rate and the frequency that the row no longer showed.
    """
    film.audio_tracks[1].label = label
    widget = TitlePanel()
    widget.set_context(doc, film.id)
    item = widget.audio_tracks.table.item(1, 1)
    assert item is not None and item.text().startswith("#2 · ")
    assert item.toolTip() == (f"{item.text()}\n{label}" if label else item.text())
