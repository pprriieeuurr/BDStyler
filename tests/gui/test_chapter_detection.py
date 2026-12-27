"""Chapters found in the video, from the chapter editor: the controls, what a detection does to
the list, what Cancel and every failure leave alone.

The panels are the real ones (``TitlePanel`` holds the editor). The detection is the fake of
``conftest.py`` (``fake_detection``: no task, no ffmpeg) unless a test says that it runs the
real task or the real ffmpeg. The job itself: ``tests/core/test_chapter_detection.py``; the
operation on the document: ``tests/gui/test_document_operations.py``.
"""

from __future__ import annotations

import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import shiboken6
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontMetrics, QTextDocument
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.core.chapter_detection import (
    DEFAULT_MIN_GAP_MINUTES,
    DetectionRequest,
    Method,
    Sensitivity,
)
from bdstyler.core.frames import Unavailable, unavailable_text
from bdstyler.encoders import ffmpeg
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.gui import chapter_editor
from bdstyler.gui.background import TaskDialog
from bdstyler.gui.chapter_editor import ChapterEditor
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.frame_loader import running_jobs
from bdstyler.gui.properties_panel import ValueCombo
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import (
    Action,
    ActionKind,
    Chapter,
    MediaInfo,
    Project,
    Title,
)
from bdstyler.tasks import (
    BackendError,
    BackendUnavailableError,
    OperationCancelled,
    TaskContext,
    ToolError,
)

if TYPE_CHECKING:
    from conftest import BreaksClip, FakeDetection

AnalysedTitle = Callable[..., Title]
MakePanel = Callable[..., TitlePanel]
BreaksClipFactory = Callable[..., "BreaksClip"]

#: The chapters of the film before a detection: names of their own, to be restored by Undo.
BEFORE = [(0, "Début"), (20_000, "Milieu")]
#: What the fake detection finds: the first chapter at 0, and two breaks.
FOUND = (0, 5_040, 13_520)
FOUND_AFTER = [(0, "Chapitre 1"), (5_040, "Chapitre 2"), (13_520, "Chapitre 3")]


@pytest.fixture
def film(analysed_title: AnalysedTitle) -> Title:
    """A minute of video with a sound, analysed, its file there, two chapters."""
    title = analysed_title(audio=(1,))
    title.chapters = [Chapter(time_ms=time_ms, name=name) for time_ms, name in BEFORE]
    return title


@pytest.fixture
def doc(qapp: QApplication, film: Title) -> ProjectDocument:
    project = Project.new("Démo")
    project.add_title(film)
    return ProjectDocument(project)


@pytest.fixture(autouse=True)
def no_slot_errors(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """An exception in a slot is printed and forgotten by Qt: here it fails the test."""
    raised: list[BaseException] = []
    monkeypatch.setattr(sys, "excepthook", lambda kind, error, trace: raised.append(error))
    yield
    assert raised == []


def chapters_of(title: Title) -> list[tuple[int, str]]:
    return [(chapter.time_ms, chapter.name) for chapter in title.sorted_chapters()]


def test_a_message_is_shown_as_written(qapp: QApplication) -> None:
    editor = ChapterEditor()
    message = "Error opening input file /tmp/<i>Film.mkv."
    editor._show(message, error=True)
    assert editor.message_label.textFormat() == Qt.TextFormat.PlainText
    document = QTextDocument()
    document.setHtml(editor.message_label.toolTip())
    assert document.toPlainText() == message
    editor.close()


def table_names(editor: ChapterEditor) -> list[str]:
    """The names of the chapters in the table, in the order of the rows."""
    items = [editor.table.item(row, 1) for row in range(editor.table.rowCount())]
    return [item.text() for item in items if item is not None]


def is_error(editor: ChapterEditor) -> bool:
    """Whether the message under the table is shown as a refusal (red)."""
    return editor.message_label.property("tone") == "error"


def choose(combo: ValueCombo, value: Method | Sensitivity) -> None:
    combo.setCurrentIndex(next(i for i in range(combo.count()) if combo.value_at(i) is value))


def current(combo: ValueCombo) -> object:
    return combo.value_at(combo.currentIndex())


# --------------------------------------------------------------------------- #
# The controls
# --------------------------------------------------------------------------- #
class TestControls:
    def test_they_start_at_the_defaults_and_hold_the_members_not_their_texts(
        self, make_panel: MakePanel
    ) -> None:
        editor = make_panel().chapters
        methods, levels = editor.method_combo, editor.sensitivity_combo
        assert [methods.value_at(i) for i in range(methods.count())] == list(Method)
        assert [levels.value_at(i) for i in range(levels.count())] == list(Sensitivity)
        assert all(isinstance(methods.value_at(i), Method) for i in range(methods.count()))
        assert [methods.itemText(i) for i in range(methods.count())] == [
            "Images noires",
            "Silences",
            "Noir et silence",
            "Changements de scène",
        ]
        assert [levels.itemText(i) for i in range(levels.count())] == [
            "Basse",
            "Normale",
            "Haute",
        ]
        assert current(methods) is Method.BLACK
        assert current(levels) is Sensitivity.NORMAL
        assert editor.gap_input.value() == DEFAULT_MIN_GAP_MINUTES == 2.0
        assert editor.detect_button.text() == "Détecter"

    def test_the_texts_follow_the_language(self, language: None, qapp: QApplication) -> None:
        assert i18n.install("en") == "en"
        editor = ChapterEditor()
        assert editor.detect_button.text() == "Detect"
        assert [editor.method_combo.itemText(i) for i in range(4)] == [
            "Black frames",
            "Silences",
            "Black and silence",
            "Scene changes",
        ]
        assert [editor.sensitivity_combo.itemText(i) for i in range(3)] == [
            "Low",
            "Normal",
            "High",
        ]
        assert editor.gap_input.suffix() == " min"

    def test_the_gap_runs_from_half_a_minute_to_four_hours(self, make_panel: MakePanel) -> None:
        # the least gap of the interface is the only floor: the request itself takes any gap
        gap = make_panel().chapters.gap_input
        assert (gap.minimum(), gap.maximum(), gap.singleStep()) == (0.5, 240.0, 0.5)
        gap.setValue(0.1)
        assert gap.value() == 0.5
        gap.setValue(1000)
        assert gap.value() == 240.0
        gap.setValue(0.74)  # one decimal
        assert gap.value() == 0.7

    def test_every_control_has_a_tooltip(self, make_panel: MakePanel) -> None:
        editor = make_panel().chapters
        for widget in (
            editor.method_combo,
            editor.gap_input,
            editor.sensitivity_combo,
            editor.detect_button,
        ):
            assert widget.toolTip()
        assert "le plus fiable" in editor.method_combo.toolTip()

    def test_they_keep_their_values_from_one_title_to_the_next(
        self, make_panel: MakePanel, doc: ProjectDocument, analysed_title: AnalysedTitle
    ) -> None:
        other = analysed_title()
        doc.project.add_title(other)
        panel = make_panel()
        editor = panel.chapters
        choose(editor.method_combo, Method.SCENES)
        choose(editor.sensitivity_combo, Sensitivity.HIGH)
        editor.gap_input.setValue(7.5)
        panel.set_context(doc, other.id)
        assert current(editor.method_combo) is Method.SCENES
        assert current(editor.sensitivity_combo) is Sensitivity.HIGH
        assert editor.gap_input.value() == 7.5

    def test_without_a_title_everything_is_off(self, qapp: QApplication) -> None:
        editor = ChapterEditor()
        for widget in (
            editor.method_combo,
            editor.gap_input,
            editor.sensitivity_combo,
            editor.detect_button,
        ):
            assert not widget.isEnabled()


class TestAvailability:
    """The button is on for a title with an analysed video, and says why not otherwise."""

    @pytest.mark.parametrize(
        ("kind", "reason"),
        [
            ("slot", Unavailable.SLOT),
            ("not analysed", Unavailable.NOT_ANALYSED),
            ("no video", Unavailable.NO_VIDEO),
        ],
    )
    def test_a_title_without_a_video_to_look_at_has_the_button_off_with_the_reason(
        self,
        kind: str,
        reason: Unavailable,
        make_panel: MakePanel,
        doc: ProjectDocument,
        analysed_title: AnalysedTitle,
        tmp_path: Path,
    ) -> None:
        audio_only = analysed_title()
        assert audio_only.media is not None
        audio_only.media = MediaInfo(path=audio_only.media.path, duration_ms=60_000)
        title = {
            "slot": Title(name="Slot"),
            "not analysed": Title(name="Raw", source_path=tmp_path / "raw.mkv"),
            "no video": audio_only,
        }[kind]
        doc.project.add_title(title)
        editor = make_panel(title).chapters
        assert not editor.detect_button.isEnabled()
        assert editor.detect_button.toolTip() == unavailable_text(reason)
        # the other controls are on: a title is there, and they only hold values
        assert editor.method_combo.isEnabled() and editor.gap_input.isEnabled()
        assert editor.sensitivity_combo.isEnabled()

    def test_a_detection_asked_for_a_title_that_is_not_there_does_nothing(
        self, make_panel: MakePanel, fake_detection: FakeDetection
    ) -> None:
        editor = make_panel().chapters
        editor.set_context(editor._doc, "inconnu")
        editor._detect()  # the button is off, but the slot is safe all the same
        assert fake_detection.texts == [] and editor.message_label.text() == ""

    def test_an_analysed_title_has_it_on(self, make_panel: MakePanel) -> None:
        editor = make_panel().chapters
        assert editor.detect_button.isEnabled()
        assert editor.detect_button.toolTip().startswith("Cherche dans la vidéo")

    def test_the_reason_follows_the_title(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        slot = Title(name="Slot")
        doc.project.add_title(slot)
        panel = make_panel(slot)
        editor = panel.chapters
        assert not editor.detect_button.isEnabled()
        panel.set_context(doc, film.id)
        assert editor.detect_button.isEnabled()
        panel.set_context(doc, slot.id)
        assert not editor.detect_button.isEnabled()

    def test_a_file_that_is_gone_is_told_at_the_click_and_nothing_runs(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        fake_detection: FakeDetection,
    ) -> None:
        # availability reads the model only, so the button is on; the click looks at the file
        assert film.source_path is not None
        film.source_path.unlink()
        editor = make_panel().chapters
        assert editor.detect_button.isEnabled()
        steps = doc.undo_stack.count()
        editor.detect_button.click()
        assert editor.message_label.text() == "Le fichier vidéo est introuvable."
        assert is_error(editor)
        assert fake_detection.texts == [] and fake_detection.requests == []
        assert doc.undo_stack.count() == steps and chapters_of(film) == BEFORE


# --------------------------------------------------------------------------- #
# A detection
# --------------------------------------------------------------------------- #
class TestDetecting:
    def test_the_chapters_are_replaced_and_the_count_told(
        self, make_panel: MakePanel, film: Title, fake_detection: FakeDetection
    ) -> None:
        fake_detection.finds(*FOUND)
        panel = make_panel()
        panel.chapters.detect_button.click()
        assert chapters_of(film) == FOUND_AFTER
        assert table_names(panel.chapters) == ["Chapitre 1", "Chapitre 2", "Chapitre 3"]
        assert panel.chapters.message_label.text() == "3 chapitres détectés."
        assert not is_error(panel.chapters)
        assert panel.chapters_box.title() == "Chapitres (3)"

    def test_an_editor_on_its_own_shows_the_new_chapters_too(
        self, doc: ProjectDocument, film: Title, fake_detection: FakeDetection
    ) -> None:
        # nobody tells it that the title changed (the panel does for its own editor): it rereads
        editor = ChapterEditor()
        editor.set_context(doc, film.id)
        fake_detection.finds(*FOUND)
        editor.detect_button.click()
        assert table_names(editor) == ["Chapitre 1", "Chapitre 2", "Chapitre 3"]

    def test_in_english(
        self,
        language: None,
        make_panel: MakePanel,
        film: Title,
        fake_detection: FakeDetection,
    ) -> None:
        assert i18n.install("en") == "en"
        fake_detection.finds(*FOUND)
        editor = make_panel().chapters
        editor.detect_button.click()
        assert editor.message_label.text() == "3 chapters detected."
        assert [name for _, name in chapters_of(film)] == ["Chapter 1", "Chapter 2", "Chapter 3"]

    def test_it_is_one_undo_step_that_brings_back_the_old_list_with_its_names(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        fake_detection: FakeDetection,
    ) -> None:
        fake_detection.finds(*FOUND)
        panel = make_panel()
        steps = doc.undo_stack.count()
        panel.chapters.detect_button.click()
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Détection des chapitres"
        doc.undo_stack.undo()
        assert chapters_of(film) == BEFORE
        assert table_names(panel.chapters) == ["Début", "Milieu"]
        doc.undo_stack.redo()
        assert chapters_of(film) == FOUND_AFTER
        assert table_names(panel.chapters) == ["Chapitre 1", "Chapitre 2", "Chapitre 3"]

    def test_the_request_holds_what_the_widgets_say(
        self, make_panel: MakePanel, film: Title, fake_detection: FakeDetection
    ) -> None:
        fake_detection.finds(*FOUND)
        editor = make_panel().chapters
        choose(editor.method_combo, Method.SCENES)
        choose(editor.sensitivity_combo, Sensitivity.HIGH)
        editor.gap_input.setValue(5.0)
        editor.detect_button.click()
        assert film.source_path is not None
        assert fake_detection.requests == [
            DetectionRequest(
                path=film.source_path.absolute(),
                duration_ms=60_000,
                method=Method.SCENES,
                sensitivity=Sensitivity.HIGH,
                min_gap_ms=300_000,
                video_stream=0,
                audio_stream=None,
                picture_stream=0,
            )
        ]

    def test_the_default_request_is_black_pictures_at_normal_every_two_minutes(
        self, make_panel: MakePanel, fake_detection: FakeDetection
    ) -> None:
        fake_detection.finds(*FOUND)
        make_panel().chapters.detect_button.click()
        (request,) = fake_detection.requests
        assert (request.method, request.sensitivity, request.min_gap_ms) == (
            Method.BLACK,
            Sensitivity.NORMAL,
            120_000,
        )

    def test_the_silences_listen_to_the_first_audio_track_of_the_title(
        self, make_panel: MakePanel, film: Title, fake_detection: FakeDetection
    ) -> None:
        fake_detection.finds(*FOUND)
        editor = make_panel().chapters
        choose(editor.method_combo, Method.BLACK_AND_SILENCE)
        editor.gap_input.setValue(0.5)
        editor.detect_button.click()
        (request,) = fake_detection.requests
        assert (request.video_stream, request.audio_stream, request.min_gap_ms) == (0, 1, 30_000)

    @pytest.mark.parametrize("method", list(Method))
    def test_the_marks_are_counted_on_the_picture_of_the_title_whatever_the_method(
        self,
        method: Method,
        make_panel: MakePanel,
        doc: ProjectDocument,
        analysed_title: AnalysedTitle,
        fake_detection: FakeDetection,
    ) -> None:
        # the title has its picture in the stream 3: even a silence, which reads no picture, is
        # put on the clock of that stream
        title = analysed_title(index=3, audio=(1,))
        doc.project.add_title(title)
        fake_detection.finds(*FOUND)
        editor = make_panel(title).chapters
        choose(editor.method_combo, method)
        editor.detect_button.click()
        (request,) = fake_detection.requests
        assert request.picture_stream == 3
        assert request.video_stream == (None if method is Method.SILENCE else 3)

    def test_the_task_runs_over_the_window_and_names_the_file(
        self, make_panel: MakePanel, film: Title, fake_detection: FakeDetection
    ) -> None:
        fake_detection.finds(*FOUND)
        panel = make_panel()
        panel.chapters.detect_button.click()
        assert film.source_path is not None
        assert fake_detection.texts == [
            f"Recherche des chapitres dans « {film.source_path.name} »…"
        ]
        assert fake_detection.parents == [panel.chapters.window()]

    def test_a_result_that_is_the_list_already_pushes_nothing(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        fake_detection: FakeDetection,
    ) -> None:
        film.chapters = [
            Chapter(time_ms=0, name="Chapitre 1"),
            Chapter(time_ms=20_000, name="Chapitre 2"),
        ]
        fake_detection.finds(0, 20_000)
        panel = make_panel()
        steps = doc.undo_stack.count()
        panel.chapters.detect_button.click()
        assert doc.undo_stack.count() == steps
        assert panel.chapters.message_label.text() == "2 chapitres détectés."

    def test_a_second_detection_is_a_second_step(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        fake_detection: FakeDetection,
    ) -> None:
        panel = make_panel()
        steps = doc.undo_stack.count()
        fake_detection.finds(*FOUND)
        panel.chapters.detect_button.click()
        fake_detection.finds(0, 30_000)
        panel.chapters.detect_button.click()
        assert doc.undo_stack.count() == steps + 2
        assert chapters_of(film) == [(0, "Chapitre 1"), (30_000, "Chapitre 2")]
        assert panel.chapters.message_label.text() == "2 chapitres détectés."
        doc.undo_stack.undo()
        assert chapters_of(film) == FOUND_AFTER

    def test_other_titles_are_left_alone(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        analysed_title: AnalysedTitle,
        fake_detection: FakeDetection,
    ) -> None:
        other = analysed_title()
        other.chapters = [Chapter(time_ms=0, name="Un")]
        doc.project.add_title(other)
        fake_detection.finds(*FOUND)
        make_panel().chapters.detect_button.click()
        assert chapters_of(other) == [(0, "Un")]

    def test_the_message_goes_with_the_next_title_shown(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        analysed_title: AnalysedTitle,
        fake_detection: FakeDetection,
    ) -> None:
        other = analysed_title()
        doc.project.add_title(other)
        fake_detection.finds(*FOUND)
        panel = make_panel()
        panel.chapters.detect_button.click()
        panel.set_context(doc, other.id)
        assert panel.chapters.message_label.text() == ""


class TestButtonsThatAskForChapters:
    @pytest.fixture
    def asking(self, film: Title) -> Callable[[int], None]:
        """``asking(number)``: the film is played from its chapter ``number`` when it ends."""

        def ask(number: int) -> None:
            film.end_action = Action(
                kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=number
            )

        return ask

    def test_fewer_chapters_than_a_button_asks_for_is_told(
        self, make_panel: MakePanel, asking: Callable[[int], None], fake_detection: FakeDetection
    ) -> None:
        asking(12)
        fake_detection.finds(*FOUND)
        editor = make_panel().chapters
        editor.detect_button.click()
        assert editor.message_label.text() == (
            "3 chapitres détectés — des boutons mènent au chapitre 12, la vidéo n'en a que 3."
        )
        assert not is_error(editor)  # the list is what was found: the user decides

    def test_in_english(
        self,
        language: None,
        make_panel: MakePanel,
        asking: Callable[[int], None],
        fake_detection: FakeDetection,
    ) -> None:
        assert i18n.install("en") == "en"
        asking(12)
        fake_detection.finds(*FOUND)
        editor = make_panel().chapters
        editor.detect_button.click()
        assert editor.message_label.text() == (
            "3 chapters detected — buttons lead to chapter 12, the video only has 3."
        )

    @pytest.mark.parametrize("number", [1, 3])
    def test_enough_chapters_say_nothing_more(
        self,
        number: int,
        make_panel: MakePanel,
        asking: Callable[[int], None],
        fake_detection: FakeDetection,
    ) -> None:
        asking(number)
        fake_detection.finds(*FOUND)
        editor = make_panel().chapters
        editor.detect_button.click()
        assert editor.message_label.text() == "3 chapitres détectés."

    def test_the_chapter_the_buttons_ask_for_is_counted_in_what_was_found(
        self, make_panel: MakePanel, asking: Callable[[int], None], fake_detection: FakeDetection
    ) -> None:
        asking(4)
        fake_detection.finds(0, 10_000, 20_000)
        editor = make_panel().chapters
        editor.detect_button.click()
        assert editor.message_label.text().endswith("chapitre 4, la vidéo n'en a que 3.")


# --------------------------------------------------------------------------- #
# What changes nothing
# --------------------------------------------------------------------------- #
class TestRefusalsAndFailures:
    """Cancel and every failure: a message, and the list, the undo stack and the clean state of
    the document as they were. None of them is an exception that reaches the user.
    """

    def untouched(self, panel: TitlePanel, doc: ProjectDocument, film: Title, steps: int) -> None:
        assert chapters_of(film) == BEFORE
        assert table_names(panel.chapters) == ["Début", "Milieu"]
        assert doc.undo_stack.count() == steps

    def test_cancel_says_so_and_changes_nothing(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        fake_detection: FakeDetection,
    ) -> None:
        doc.undo_stack.setClean()
        panel = make_panel()
        steps = doc.undo_stack.count()
        fake_detection.fail_with(OperationCancelled())
        panel.chapters.detect_button.click()
        assert panel.chapters.message_label.text() == (
            "Détection annulée : les chapitres n'ont pas changé."
        )
        assert not is_error(panel.chapters)  # a stop that was asked for is not an error
        self.untouched(panel, doc, film, steps)
        assert doc.undo_stack.isClean()

    @pytest.mark.parametrize(
        "error",
        [
            FfmpegError("ffmpeg a échoué (code 1) : Stream specifier ':5' matches no streams"),
            BackendUnavailableError("« ffmpeg » est introuvable : installez-le."),
            BackendUnavailableError(
                "Ce « ffmpeg » ne sait pas faire cette détection : le filtre « scdet » lui manque."
            ),
            BackendError("La détection n'a pas pu utiliser son dossier temporaire : refusé"),
        ],
        ids=["ffmpeg fails", "no ffmpeg", "no filter", "no temporary folder"],
    )
    def test_a_failure_is_shown_in_red_and_changes_nothing(
        self,
        error: Exception,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        fake_detection: FakeDetection,
    ) -> None:
        doc.undo_stack.setClean()
        panel = make_panel()
        steps = doc.undo_stack.count()
        fake_detection.fail_with(error)
        panel.chapters.detect_button.click()
        assert panel.chapters.message_label.text() == str(error)
        assert is_error(panel.chapters)
        self.untouched(panel, doc, film, steps)
        assert doc.undo_stack.isClean()

    def test_nothing_found_is_told_and_changes_nothing(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        fake_detection: FakeDetection,
    ) -> None:
        fake_detection.finds(0)
        panel = make_panel()
        steps = doc.undo_stack.count()
        panel.chapters.detect_button.click()
        assert panel.chapters.message_label.text().startswith("Aucune coupure trouvée")
        assert is_error(panel.chapters)
        self.untouched(panel, doc, film, steps)

    @pytest.mark.parametrize("method", [Method.SILENCE, Method.BLACK_AND_SILENCE])
    def test_a_file_without_sound_refuses_the_methods_that_listen_before_anything_runs(
        self,
        method: Method,
        make_panel: MakePanel,
        doc: ProjectDocument,
        analysed_title: AnalysedTitle,
        fake_detection: FakeDetection,
    ) -> None:
        silent = analysed_title()  # no audio stream
        silent.chapters = [Chapter(time_ms=0, name="Seul")]
        doc.project.add_title(silent)
        editor = make_panel(silent).chapters
        choose(editor.method_combo, method)
        steps = doc.undo_stack.count()
        editor.detect_button.click()
        assert editor.message_label.text() == (
            "Ce fichier n'a pas de piste audio : la détection des silences est impossible."
        )
        assert is_error(editor)
        assert fake_detection.texts == []  # no dialog, no ffmpeg
        assert chapters_of(silent) == [(0, "Seul")] and doc.undo_stack.count() == steps

    def test_the_same_file_without_sound_is_searched_for_black_pictures(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        analysed_title: AnalysedTitle,
        fake_detection: FakeDetection,
    ) -> None:
        silent = analysed_title()
        doc.project.add_title(silent)
        fake_detection.finds(*FOUND)
        make_panel(silent).chapters.detect_button.click()
        assert chapters_of(silent) == FOUND_AFTER

    def test_a_refusal_clears_the_message_of_the_detection_before_it(
        self, make_panel: MakePanel, fake_detection: FakeDetection
    ) -> None:
        fake_detection.finds(*FOUND)
        editor = make_panel().chapters
        editor.detect_button.click()
        assert not is_error(editor)
        fake_detection.fail_with(FfmpegError("ffmpeg a échoué"))
        editor.detect_button.click()
        assert editor.message_label.text() == "ffmpeg a échoué" and is_error(editor)
        fake_detection.fail_with(OperationCancelled())
        editor.detect_button.click()
        assert not is_error(editor)  # the red of the failure is gone


#: What a failure can hold that has no space to break a line at: a Windows path and a UNC one, a
#: very long name, and the text of a filter graph, as ffmpeg quotes them.
UNBREAKABLE = {
    "a word": "x" * 120,
    "a Windows path": (
        "ffmpeg s'est arrêté en erreur (code 234) : "
        r"C:\Users\Léa\Videos\Captures\Télévision\Enregistrements_2024_12_08_Soirée_film.mkv"
        ": No such file or directory"
    ),
    "a UNC path": r"\\NAS-SALON\partage_familial\films\haute_definition\le_film_de_la_soiree.mkv",
    "a graph": (
        "ffmpeg s'est arrêté en erreur (code 8) : "
        "[0:0]scale=320:-2:flags=area,blackdetect=d=0.5:pix_th=0.1[o0];"
        "[0:1]silencedetect=noise=-35dB:d=1.5[o1] | Stream map matches no streams"
    ),
}
#: The width of the panel of a title in the window at its narrowest.
PANEL_WIDTH = 310


class TestMessageRoom:
    """A failure message holds what ffmpeg quoted, a path or a filter graph with no space in it:
    the panel stays as wide as it was, the whole text is there for whoever hovers it.
    """

    @staticmethod
    def narrow(
        make_panel: MakePanel, qapp: QApplication, fake_detection: FakeDetection, text: str
    ) -> tuple[TitlePanel, ChapterEditor, tuple[int, int, int, bool]]:
        """The panel at its narrowest, after a failure that says ``text``, and its room before
        the failure: what the editor asks for and the width it gets, what the whole panel asks
        for, whether it scrolls sideways."""
        panel = make_panel(shown=False)
        panel.setFixedWidth(PANEL_WIDTH)
        panel.show()
        qapp.processEvents()
        editor = panel.chapters
        room = TestMessageRoom.room(panel)
        fake_detection.fail_with(ToolError(text))
        editor.detect_button.click()
        qapp.processEvents()
        return panel, editor, room

    @staticmethod
    def room(panel: TitlePanel) -> tuple[int, int, int, bool]:
        content = panel.widget()
        assert content is not None
        return (
            panel.chapters.minimumSizeHint().width(),
            panel.chapters.width(),
            content.minimumSizeHint().width(),
            panel.horizontalScrollBar().isVisible(),
        )

    @pytest.mark.parametrize("name", i18n.available_languages())
    @pytest.mark.parametrize("text", list(UNBREAKABLE.values()), ids=list(UNBREAKABLE))
    def test_a_message_with_no_space_does_not_widen_the_panel(
        self,
        text: str,
        name: str,
        make_panel: MakePanel,
        qapp: QApplication,
        fake_detection: FakeDetection,
        language: None,
    ) -> None:
        assert i18n.install(name) == name
        panel, editor, before = self.narrow(make_panel, qapp, fake_detection, text)
        assert is_error(editor)
        label = editor.message_label
        # the editor asks for what it asked for before (the panel has other parts that may ask
        # for more than 310 px, with or without a message: it is the message that must not)
        assert before[0] <= PANEL_WIDTH
        assert self.room(panel) == before
        assert label.width() <= editor.width()
        # the label is as tall as its text needs at that width: it wraps, it does not clip
        assert label.height() >= label.heightForWidth(label.width())

    @pytest.mark.parametrize("text", list(UNBREAKABLE.values()), ids=list(UNBREAKABLE))
    def test_the_whole_text_is_the_tooltip(
        self,
        text: str,
        make_panel: MakePanel,
        qapp: QApplication,
        fake_detection: FakeDetection,
    ) -> None:
        _, editor, _ = self.narrow(make_panel, qapp, fake_detection, text)
        assert editor.message_label.toolTip() == text

    @pytest.mark.parametrize("text", list(UNBREAKABLE.values()), ids=list(UNBREAKABLE))
    def test_the_message_says_what_the_error_says_and_nothing_more(
        self,
        text: str,
        make_panel: MakePanel,
        qapp: QApplication,
        fake_detection: FakeDetection,
    ) -> None:
        # the places where a line may break are invisible: take them away and it is the text
        _, editor, _ = self.narrow(make_panel, qapp, fake_detection, text)
        assert editor.message_label.text().replace("\u200b", "") == text

    def test_a_short_message_is_shown_as_it_is(
        self, make_panel: MakePanel, qapp: QApplication, fake_detection: FakeDetection
    ) -> None:
        text = "ffmpeg a échoué (code 1) : Stream specifier ':5' matches no streams"
        _, editor, _ = self.narrow(make_panel, qapp, fake_detection, text)
        assert editor.message_label.text() == text

    def test_a_message_with_spaces_wraps_at_them_in_as_many_lines_as_it_needs(
        self, make_panel: MakePanel, qapp: QApplication, fake_detection: FakeDetection
    ) -> None:
        text = " ".join(["Ce « ffmpeg » ne sait pas faire cette détection"] * 4)
        _, editor, _ = self.narrow(make_panel, qapp, fake_detection, text)
        label = editor.message_label
        line = QFontMetrics(label.font()).height()
        assert label.height() >= 3 * line  # four sentences at 310 px: several lines

    def test_the_tooltip_goes_with_the_message(
        self, make_panel: MakePanel, qapp: QApplication, fake_detection: FakeDetection
    ) -> None:
        _, editor, _ = self.narrow(make_panel, qapp, fake_detection, UNBREAKABLE["a graph"])
        fake_detection.fail_with(OperationCancelled())
        editor.detect_button.click()
        assert editor.message_label.toolTip() == editor.message_label.text()
        fake_detection.finds(*FOUND)
        editor.detect_button.click()
        assert editor.message_label.toolTip() == editor.message_label.text()

    def test_a_message_that_is_cleared_leaves_no_tooltip(
        self, make_panel: MakePanel, qapp: QApplication, fake_detection: FakeDetection
    ) -> None:
        _, editor, _ = self.narrow(make_panel, qapp, fake_detection, UNBREAKABLE["a UNC path"])
        editor._show("")
        assert not editor.message_label.isVisible() and editor.message_label.toolTip() == ""


class TestWhileTheDialogIsOpen:
    def test_a_detection_for_a_title_that_is_not_shown_any_more_changes_nothing(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        analysed_title: AnalysedTitle,
        fake_detection: FakeDetection,
    ) -> None:
        other = analysed_title()
        other.chapters = [Chapter(time_ms=0, name="Un")]
        doc.project.add_title(other)
        panel = make_panel()
        steps = doc.undo_stack.count()
        fake_detection.finds(*FOUND)
        fake_detection.meanwhile = lambda: panel.set_context(doc, other.id)
        panel.chapters.detect_button.click()
        assert chapters_of(film) == BEFORE and chapters_of(other) == [(0, "Un")]
        assert doc.undo_stack.count() == steps
        assert panel.chapters.message_label.text() == ""  # a message about another title

    def test_a_detection_that_fails_for_a_title_that_is_not_shown_says_nothing(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        analysed_title: AnalysedTitle,
        fake_detection: FakeDetection,
    ) -> None:
        other = analysed_title()
        doc.project.add_title(other)
        panel = make_panel()
        fake_detection.fail_with(FfmpegError("ffmpeg a échoué"))
        fake_detection.meanwhile = lambda: panel.set_context(doc, other.id)
        panel.chapters.detect_button.click()
        assert panel.chapters.message_label.text() == ""

    def test_a_detection_for_another_document_changes_neither(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        fake_detection: FakeDetection,
    ) -> None:
        project = Project.new("Autre")
        project.add_title(film)  # the same title (the same id) in another document
        other = ProjectDocument(project)
        panel = make_panel()
        fake_detection.finds(*FOUND)
        fake_detection.meanwhile = lambda: panel.chapters.set_context(other, film.id)
        panel.chapters.detect_button.click()
        assert chapters_of(film) == BEFORE
        assert doc.undo_stack.count() == 0 and other.undo_stack.count() == 0

    def test_an_editor_that_was_deleted_meanwhile_gets_no_message_and_no_error(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        fake_detection: FakeDetection,
    ) -> None:
        panel = make_panel()
        editor = panel.chapters
        steps = doc.undo_stack.count()
        fake_detection.finds(*FOUND)
        fake_detection.meanwhile = lambda: shiboken6.delete(panel)
        editor._detect()  # the slot itself: Qt would be in the middle of the click otherwise
        assert not shiboken6.isValid(editor)
        assert chapters_of(film) == BEFORE and doc.undo_stack.count() == steps


# --------------------------------------------------------------------------- #
# The real task, behind its dialog
# --------------------------------------------------------------------------- #
def when_shown(parent: TitlePanel, act: Callable[[TaskDialog], bool]) -> None:
    """Calls ``act`` on the task's dialog, from the interface thread, until it returns True."""

    def look() -> None:
        dialogs = [d for d in parent.findChildren(TaskDialog) if d.isVisible()]
        if not dialogs or not act(dialogs[0]):
            QTimer.singleShot(5, look)

    QTimer.singleShot(0, look)


def visible_dialogs(panel: TitlePanel) -> list[TaskDialog]:
    return [dialog for dialog in panel.findChildren(TaskDialog) if dialog.isVisible()]


class TestTheRealTask:
    """``run_task`` for real (a worker thread, a modal dialog); the detection is a stub."""

    def test_the_detection_runs_in_the_worker_thread_and_the_dialog_is_gone_after(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        ran: dict[str, object] = {}

        def stub(request: DetectionRequest, context: TaskContext) -> list[Chapter]:
            ran["worker"] = threading.current_thread() is not threading.main_thread()
            ran["request"] = request
            context.report("Recherche…", 0.5)
            return [Chapter(time_ms=time_ms, name=f"Coupure {time_ms}") for time_ms in FOUND]

        monkeypatch.setattr(chapter_editor, "detect_chapters", stub)
        panel = make_panel()
        steps = doc.undo_stack.count()
        panel.chapters.detect_button.click()
        assert ran["worker"] is True
        assert isinstance(ran["request"], DetectionRequest)
        assert [name for _, name in chapters_of(film)] == [f"Coupure {t}" for t in FOUND]
        assert doc.undo_stack.count() == steps + 1
        assert panel.chapters.message_label.text() == "3 chapitres détectés."
        assert visible_dialogs(panel) == []

    def test_a_stop_through_the_dialog_changes_nothing(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def until_stopped(request: DetectionRequest, context: TaskContext) -> list[Chapter]:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                context.report("Recherche…", 0.1)  # raises once the dialog asks to stop
                time.sleep(0.002)
            raise AssertionError("the task was never asked to stop")

        monkeypatch.setattr(chapter_editor, "detect_chapters", until_stopped)
        doc.undo_stack.setClean()
        panel = make_panel()
        steps = doc.undo_stack.count()

        def cancel(dialog: TaskDialog) -> bool:
            dialog.cancel_button.click()
            return True

        when_shown(panel, cancel)
        panel.chapters.detect_button.click()
        assert panel.chapters.message_label.text() == (
            "Détection annulée : les chapitres n'ont pas changé."
        )
        assert not is_error(panel.chapters)
        assert chapters_of(film) == BEFORE and doc.undo_stack.count() == steps
        assert doc.undo_stack.isClean()
        assert visible_dialogs(panel) == []

    def test_an_error_of_the_task_comes_back_as_a_message(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def fails(request: DetectionRequest, context: TaskContext) -> list[Chapter]:
            raise FfmpegError("ffmpeg a échoué (code 8)")

        monkeypatch.setattr(chapter_editor, "detect_chapters", fails)
        panel = make_panel()
        steps = doc.undo_stack.count()
        panel.chapters.detect_button.click()
        assert panel.chapters.message_label.text() == "ffmpeg a échoué (code 8)"
        assert is_error(panel.chapters)
        assert chapters_of(film) == BEFORE and doc.undo_stack.count() == steps
        assert visible_dialogs(panel) == []

    def test_a_missing_ffmpeg_is_a_message_through_the_whole_chain(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: None)
        panel = make_panel()
        steps = doc.undo_stack.count()
        panel.chapters.detect_button.click()
        assert "ffmpeg" in panel.chapters.message_label.text()
        assert "introuvable" in panel.chapters.message_label.text()
        assert is_error(panel.chapters)
        assert chapters_of(film) == BEFORE and doc.undo_stack.count() == steps
        assert visible_dialogs(panel) == []


# --------------------------------------------------------------------------- #
# With ffmpeg
# --------------------------------------------------------------------------- #
@pytest.mark.usefixtures("real_tools")
class TestWithFfmpeg:
    @pytest.fixture
    def clip_title(
        self, doc: ProjectDocument, analysed_clip: Callable[[BreaksClip], Title]
    ) -> Callable[[BreaksClip], Title]:
        """``clip_title(clip)``: the clip, analysed as the window does, added to the project."""

        def add(clip: BreaksClip) -> Title:
            title = analysed_clip(clip)
            doc.project.add_title(title)
            return title

        return add

    def test_the_black_pictures_of_a_real_clip_become_chapters_and_undo_brings_back_the_list(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        breaks_clip: BreaksClipFactory,
        clip_title: Callable[[BreaksClip], Title],
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        scratch = tmp_path / "scratch"
        scratch.mkdir()
        monkeypatch.setattr(tempfile, "tempdir", str(scratch))
        title = clip_title(breaks_clip("mkv"))
        before = chapters_of(title)
        panel = make_panel(title)
        editor = panel.chapters
        # the clip lasts 22 s: the least gap of the interface (30 s) would leave one chapter
        editor.gap_input.setDecimals(2)
        editor.gap_input.setMinimum(0.01)
        editor.gap_input.setValue(0.05)  # 3 s
        steps = doc.undo_stack.count()
        editor.detect_button.click()
        found = chapters_of(title)
        assert [name for _, name in found] == ["Chapitre 1", "Chapitre 2", "Chapitre 3"]
        assert found[0][0] == 0
        assert abs(found[1][0] / 1000 - 5.04) <= 0.1
        assert abs(found[2][0] / 1000 - 13.52) <= 0.1
        assert editor.message_label.text() == "3 chapitres détectés." and not is_error(editor)
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert chapters_of(title) == before
        assert visible_dialogs(panel) == []
        assert list(scratch.iterdir()) == []  # a pass over the picture alone makes no folder
        assert running_jobs() == 0  # (and no preview left reading the file)

    @pytest.mark.usefixtures("ffmpeg_8_1_log")
    @pytest.mark.parametrize("method", [Method.BLACK, Method.SILENCE])
    def test_an_ffmpeg_that_names_its_detectors_by_their_place_in_the_graph_still_finds_the_breaks(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        breaks_clip: BreaksClipFactory,
        clip_title: Callable[[BreaksClip], Title],
        method: Method,
    ) -> None:
        # what ffmpeg 8.1 and later write: no finding was recognised, and every search ended in
        # "no break found" on a file full of them
        title = clip_title(breaks_clip("mkv"))
        editor = make_panel(title).chapters
        choose(editor.method_combo, method)
        editor.gap_input.setDecimals(2)
        editor.gap_input.setMinimum(0.01)
        editor.gap_input.setValue(0.05)  # 3 s
        editor.detect_button.click()
        found = [time_ms / 1000 for time_ms, _ in chapters_of(title)]
        assert len(found) == 3 and found[0] == 0, editor.message_label.text()
        expected = (5.04, 13.52) if method is Method.BLACK else (6.0, 17.0)
        assert abs(found[1] - expected[0]) <= 0.1 and abs(found[2] - expected[1]) <= 0.1
        assert editor.message_label.text() == "3 chapitres détectés." and not is_error(editor)

    def test_the_sound_of_a_real_clip_gives_its_silences(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        breaks_clip: BreaksClipFactory,
        clip_title: Callable[[BreaksClip], Title],
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        scratch = tmp_path / "scratch"
        scratch.mkdir()
        monkeypatch.setattr(tempfile, "tempdir", str(scratch))
        title = clip_title(breaks_clip("mkv"))
        editor = make_panel(title).chapters
        choose(editor.method_combo, Method.SILENCE)
        editor.gap_input.setDecimals(2)
        editor.gap_input.setMinimum(0.01)
        editor.gap_input.setValue(0.05)
        editor.detect_button.click()
        found = [time_ms / 1000 for time_ms, _ in chapters_of(title)]
        assert len(found) == 3 and found[0] == 0
        assert abs(found[1] - 6.0) <= 0.1 and abs(found[2] - 17.0) <= 0.1
        assert list(scratch.iterdir()) == []  # the folder that aligned the clocks is gone

    def test_the_silences_of_a_capture_whose_picture_starts_late_are_on_the_picture(
        self,
        make_panel: MakePanel,
        breaks_clip: BreaksClipFactory,
        clip_title: Callable[[BreaksClip], Title],
    ) -> None:
        # the picture of this transport stream starts half a second after its sound: a silence
        # that ends at 6 s of the sound ends at 5.5 s of the picture, where the black picture
        # of the window is counted
        clip = breaks_clip("ts", None, video_delay=0.5)
        title = clip_title(clip)
        editor = make_panel(title).chapters
        editor.gap_input.setDecimals(2)
        editor.gap_input.setMinimum(0.01)
        editor.gap_input.setValue(0.05)
        choose(editor.method_combo, Method.SILENCE)
        editor.detect_button.click()
        silences = [time_ms / 1000 for time_ms, _ in chapters_of(title)]
        assert len(silences) == 3 and silences[0] == 0
        assert abs(silences[1] - clip.silence_ends[0]) <= 0.1
        assert abs(silences[2] - clip.silence_ends[1]) <= 0.1
        assert abs(silences[1] - 5.5) <= 0.1  # and not the 6 s of a clock that starts at the sound
        choose(editor.method_combo, Method.BLACK)
        editor.detect_button.click()
        blacks = [time_ms / 1000 for time_ms, _ in chapters_of(title)]
        assert abs(blacks[1] - clip.black_ends[0]) <= 0.1

    def test_the_default_gap_of_two_minutes_finds_nothing_in_a_clip_of_22_seconds(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        breaks_clip: BreaksClipFactory,
        clip_title: Callable[[BreaksClip], Title],
    ) -> None:
        title = clip_title(breaks_clip("mkv"))
        before = chapters_of(title)
        steps = doc.undo_stack.count()
        editor = make_panel(title).chapters
        editor.detect_button.click()
        assert editor.message_label.text().startswith("Aucune coupure trouvée")
        assert is_error(editor)
        assert chapters_of(title) == before and doc.undo_stack.count() == steps
