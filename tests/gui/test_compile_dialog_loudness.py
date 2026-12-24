"""The loudness of the disc in the "Compile disc" dialog: the box, what a choice does to the
project, to the checks and to the undo stack of the main window.

The writer is the real one for what it refuses and for the sizes (no encoding happens here: the
dialog is only looked at, never started, except to see what a started dialog disables); the rest
of the dialog is tested in ``test_compile_dialog.py``, and the box alone in
``test_loudness_box.py``.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest
from PySide6.QtWidgets import QApplication, QFormLayout

from bdstyler import i18n
from bdstyler.core.disc_choices import NORMALIZE_LOUDNESS
from bdstyler.core.tracks import with_audio_mode
from bdstyler.gui.compile_dialog import MIN_WIDTH, CompileDialog, DiscChoice, Phase
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.loudness_box import LoudnessBox
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import (
    Ac3BitRate,
    AudioMode,
    AudioStreamInfo,
    Project,
    Title,
    VideoQuality,
)

if TYPE_CHECKING:
    from conftest import DialogReading

# The sample project cites videos: they must exist to be assessed.
pytestmark = pytest.mark.usefixtures("sample_media")

LANGUAGES = ("fr", "en", "de", "es", "it", "pl")
#: The ninety minutes of a film, in ms.
FILM = 5_400_000
#: What the checks say of an AC-3 sound that would be copied and is encoded again.
REENCODED = "serait copiée telle quelle"
#: ... and of a sound that is kept, that the loudness does not touch.
NOT_NORMALIZED = "n'est pas réglé"


@pytest.fixture
def with_sound(
    sample_project: Project, analysed_title: Callable[..., Title]
) -> Callable[..., Project]:
    """``with_sound(codec, channels=6, bit_rate=384_000, mode=AudioMode.AUTO, profile=None)``: the
    sample project whose films have one audio track of this kind (an AC-3 sound, a DTS one…), and
    what the disc is asked to do with it.
    """

    def make(
        codec: str,
        channels: int = 6,
        bit_rate: int | None = 384_000,
        mode: AudioMode = AudioMode.AUTO,
        profile: str | None = None,
    ) -> Project:
        for title in sample_project.titles:
            made = analysed_title(FILM, audio=(1,))
            assert made.media is not None
            made.media.audio[0] = AudioStreamInfo(
                index=1, codec=codec, channels=channels, bit_rate=bit_rate, profile=profile
            )
            title.source_path, title.media = made.source_path, made.media
            title.audio_tracks = with_audio_mode(made.audio_tracks, 1, mode)
        return sample_project

    return make


def fitted_rate(reading: type[DialogReading], dialog: CompileDialog) -> float:
    """The average rate (Mbit/s) that the checks give the video fitted to the disc."""
    (line,) = (each for each in reading.lines(dialog) if "Vidéo ajustée au" in each)
    found = re.search(r"([\d,]+) Mbit/s en moyenne", line)
    assert found is not None, line
    return float(found.group(1).replace(",", "."))


def said(reading: type[DialogReading], dialog: CompileDialog, text: str) -> int:
    """How many lines of the checks say ``text``."""
    return sum(text in line for line in reading.lines(dialog))


class TestTheBox:
    def test_it_is_in_the_form_under_the_ac3_rate(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        form = dialog.ac3_combo.parentWidget().layout()
        assert isinstance(form, QFormLayout)
        row, _ = form.getWidgetPosition(dialog.loudness_box)
        assert row == form.getWidgetPosition(dialog.ac3_combo)[0] + 1
        assert isinstance(dialog.loudness_box, LoudnessBox)
        assert dialog.loudness_box.text() == NORMALIZE_LOUDNESS.name

    @pytest.mark.parametrize("value", [False, True])
    def test_it_starts_on_the_value_of_the_project(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project, value: bool
    ) -> None:
        sample_project.disc.normalize_loudness = value
        assert make_dialog().loudness_box.isChecked() is value

    def test_a_new_project_starts_unchecked(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        assert not make_dialog().loudness_box.isChecked()

    def test_a_choice_goes_into_the_project_once(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        asked: list[tuple[str, DiscChoice]] = []

        def ask(name: str, value: DiscChoice) -> None:
            asked.append((name, value))
            setattr(sample_project.disc, name, value)

        dialog = make_dialog(set_disc_field=ask)
        dialog.loudness_box.click()
        assert asked == [("normalize_loudness", True)]
        assert asked[0][1] is True  # a bool, not "on" nor the text of the project file
        assert sample_project.disc.normalize_loudness is True
        dialog.loudness_box.click()
        assert asked[1:] == [("normalize_loudness", False)]
        assert sample_project.disc.normalize_loudness is False

    def test_without_a_window_the_dialog_sets_the_project_itself(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        dialog = make_dialog()
        dialog.loudness_box.click()
        assert sample_project.disc.normalize_loudness is True
        dialog.loudness_box.click()
        assert sample_project.disc.normalize_loudness is False

    def test_it_changes_nothing_else_of_the_disc(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        before = repr(sample_project.disc)
        dialog = make_dialog()
        dialog.loudness_box.click()
        assert repr(sample_project.disc) == before.replace(
            "normalize_loudness=False", "normalize_loudness=True"
        )
        assert dialog.ac3_combo.currentData() == "auto"

    def test_it_cannot_be_changed_once_the_compilation_has_started(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        writers: SimpleNamespace,
    ) -> None:
        dialog = make_dialog(writer=writers.empty_disc())
        assert dialog.loudness_box.isEnabled()
        assert dialog.start()
        assert dialog.phase is Phase.RUNNING and not dialog.loudness_box.isEnabled()
        assert dialog.wait()
        assert not dialog.loudness_box.isEnabled()  # a finished compilation is not set again
        assert sample_project.disc.normalize_loudness is False

    @pytest.mark.parametrize("name", LANGUAGES)
    @pytest.mark.usefixtures("roomy_screen")
    def test_the_dialog_keeps_its_minimum_width(
        self, make_dialog: Callable[..., CompileDialog], language: None, name: str
    ) -> None:
        i18n.install(name)
        dialog = make_dialog()
        assert dialog.loudness_box.text() == NORMALIZE_LOUDNESS.name
        assert dialog.minimumSizeHint().width() <= dialog.minimumWidth() == MIN_WIDTH
        # the text of the box is not cut off by the room the form gives it
        assert dialog.loudness_box.width() >= dialog.loudness_box.sizeHint().width()


class TestTheChecks:
    def test_a_copied_ac3_is_encoded_again_and_the_dialog_says_so(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_sound: Callable[..., Project],
        reading: type[DialogReading],
    ) -> None:
        dialog = make_dialog(with_sound("ac3"))
        assert said(reading, dialog, REENCODED) == 0
        dialog.loudness_box.click()
        assert said(reading, dialog, REENCODED) == 2  # the two films
        assert any("-23 LUFS" in line for line in reading.lines(dialog))
        dialog.loudness_box.click()
        assert said(reading, dialog, REENCODED) == 0
        assert dialog.compile_button.isEnabled()  # a warning, not a refusal

    def test_the_picture_fitted_to_the_disc_gets_what_the_encoded_sound_leaves(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_sound: Callable[..., Project],
        reading: type[DialogReading],
    ) -> None:
        # a copy counts for the most that an AC-3 track can take, an encoded one for its rate
        project = with_sound("ac3")
        project.disc.video_quality = VideoQuality.FIT
        dialog = make_dialog(project)
        copied = fitted_rate(reading, dialog)
        dialog.loudness_box.click()
        assert fitted_rate(reading, dialog) > copied
        dialog.loudness_box.click()
        assert fitted_rate(reading, dialog) == copied

    def test_the_rate_of_the_ac3_that_is_chosen_is_the_one_of_the_encoded_sound(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_sound: Callable[..., Project],
        reading: type[DialogReading],
    ) -> None:
        project = with_sound("ac3")
        project.disc.video_quality = VideoQuality.FIT
        project.disc.normalize_loudness = True
        dialog = make_dialog(project)
        automatic = fitted_rate(reading, dialog)
        dialog.ac3_combo.setCurrentIndex(len(Ac3BitRate) - 1)  # 640 kb/s
        assert fitted_rate(reading, dialog) < automatic
        assert said(reading, dialog, "640 kb/s") == 2

    def test_a_sound_that_is_kept_is_said_not_to_be_touched(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_sound: Callable[..., Project],
        reading: type[DialogReading],
    ) -> None:
        dialog = make_dialog(
            with_sound("dts", bit_rate=1_509_000, mode=AudioMode.KEEP, profile="DTS")
        )
        assert said(reading, dialog, NOT_NORMALIZED) == 0
        dialog.loudness_box.click()
        assert said(reading, dialog, NOT_NORMALIZED) == 2
        assert said(reading, dialog, REENCODED) == 0
        dialog.loudness_box.click()
        assert said(reading, dialog, NOT_NORMALIZED) == 0

    def test_a_sound_that_is_encoded_anyway_has_no_warning_about_the_loudness(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_sound: Callable[..., Project],
        reading: type[DialogReading],
    ) -> None:
        dialog = make_dialog(with_sound("aac", channels=2, bit_rate=128_000))
        dialog.loudness_box.click()
        assert said(reading, dialog, REENCODED) == said(reading, dialog, NOT_NORMALIZED) == 0
        assert dialog.compile_button.isEnabled()

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_warning_is_in_the_language_of_the_interface(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_sound: Callable[..., Project],
        reading: type[DialogReading],
        language: None,
        name: str,
    ) -> None:
        i18n.install(name)
        dialog = make_dialog(with_sound("ac3"))
        dialog.loudness_box.click()
        lines = [line for line in reading.lines(dialog) if "-23" in line and "LUFS" in line]
        assert len(lines) == 2
        assert (name == "fr") == all(REENCODED in line for line in lines)


class TestMainWindow:
    @pytest.fixture
    def window(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path, writers: SimpleNamespace
    ) -> MainWindow:
        win = MainWindow(
            ProjectDocument(sample_project, tmp_path / "demo.bdstyler"), restore_state=False
        )
        win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        win.disc_writer = writers.refusing
        win.show()
        qapp.processEvents()
        return win

    def test_a_choice_is_one_step_that_can_be_undone_and_redone(self, window: MainWindow) -> None:
        disc, stack = window.document.project.disc, window.document.undo_stack
        dialog = window.compile_disc()
        dialog.loudness_box.click()
        assert disc.normalize_loudness is True and window.document.is_modified
        assert [stack.text(i) for i in range(stack.count())] == ["Normalisation du volume"]
        dialog.reject()
        window.act_undo.trigger()
        assert disc.normalize_loudness is False and not window.document.is_modified
        reopened = window.compile_disc()  # it reads the project again
        assert not reopened.loudness_box.isChecked()
        reopened.reject()
        window.act_redo.trigger()
        assert disc.normalize_loudness is True
        again = window.compile_disc()
        assert again.loudness_box.isChecked()
        again.reject()

    def test_a_box_that_is_unchecked_again_is_a_second_step(self, window: MainWindow) -> None:
        stack = window.document.undo_stack
        dialog = window.compile_disc()
        dialog.loudness_box.click()
        dialog.loudness_box.click()
        assert stack.count() == 2
        assert not window.document.project.disc.normalize_loudness
        window.act_undo.trigger()
        assert window.document.project.disc.normalize_loudness is True
        dialog.reject()

    def test_the_undo_step_is_in_the_language_of_the_interface(
        self, window: MainWindow, language: None
    ) -> None:
        i18n.install("en")
        dialog = window.compile_disc()
        dialog.loudness_box.click()
        assert window.document.undo_stack.undoText() == "Volume normalization"
        dialog.reject()

    def test_a_field_that_is_no_choice_of_the_disc_is_refused(self, window: MainWindow) -> None:
        with pytest.raises(KeyError):
            window._set_disc_field("volume_label", True)
        assert window.document.undo_stack.count() == 0
