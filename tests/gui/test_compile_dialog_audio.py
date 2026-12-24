"""The bit rate of the AC-3 sound in the "Compile disc" dialog: the list, what a choice does to the
project, to the checks and to the undo stack of the main window.

The writer is the real one for what it refuses and for the sizes (no encoding happens here: the
dialog is only looked at, never started); the rest of the dialog is tested in
``test_compile_dialog.py``.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest
from PySide6.QtWidgets import QApplication, QLabel

from bdstyler import i18n
from bdstyler.core.disc_choices import AC3_BIT_RATE
from bdstyler.gui.compile_dialog import MIN_WIDTH, CompileDialog, DiscChoice
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import Ac3BitRate, AudioStreamInfo, Project, Title, VideoQuality

if TYPE_CHECKING:
    from conftest import DialogReading

# The sample project cites videos: they must exist to be assessed.
pytestmark = pytest.mark.usefixtures("sample_media")

LANGUAGES = ("fr", "en", "de", "es", "it", "pl")
#: The ninety minutes of a film, in ms.
FILM = 5_400_000


def fitted_rate(reading: type[DialogReading], dialog: CompileDialog) -> float:
    """The average rate (Mbit/s) that the checks give the video fitted to the disc."""
    (line,) = (each for each in reading.lines(dialog) if "Vidéo ajustée au" in each)
    found = re.search(r"([\d,]+) Mbit/s en moyenne", line)
    assert found is not None, line
    return float(found.group(1).replace(",", "."))


class TestTheList:
    @pytest.mark.parametrize("rate", list(Ac3BitRate))
    def test_it_offers_automatic_and_the_rates_and_starts_on_the_projects(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project, rate: Ac3BitRate
    ) -> None:
        sample_project.disc.ac3_bit_rate = rate
        combo = make_dialog().ac3_combo
        assert [combo.itemText(i) for i in range(combo.count())] == [
            "Automatique (192 / 448 kb/s)",
            "192 kb/s",
            "224 kb/s",
            "256 kb/s",
            "320 kb/s",
            "384 kb/s",
            "448 kb/s",
            "512 kb/s",
            "576 kb/s",
            "640 kb/s",
        ]
        assert combo.currentData() == rate.value
        assert combo.currentIndex() == list(Ac3BitRate).index(rate)
        assert combo.toolTip() == AC3_BIT_RATE.option(rate).tooltip  # the closed list says it too

    def test_the_label_of_the_row_names_the_list(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        label = next(each for each in dialog.findChildren(QLabel) if each.text() == "Débit AC-3 :")
        assert label.buddy() is dialog.ac3_combo

    def test_a_default_project_starts_on_automatic(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        assert make_dialog().ac3_combo.currentData() == "auto"

    def test_a_choice_goes_into_the_project_once(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        asked: list[tuple[str, DiscChoice]] = []

        def ask(name: str, value: DiscChoice) -> None:
            asked.append((name, value))
            setattr(sample_project.disc, name, value)

        dialog = make_dialog(set_disc_field=ask)
        dialog.ac3_combo.setCurrentIndex(5)
        assert asked == [("ac3_bit_rate", Ac3BitRate.K384)]
        assert sample_project.disc.ac3_bit_rate is Ac3BitRate.K384
        assert isinstance(asked[0][1], Ac3BitRate)  # not the plain text of the project file
        assert "kb/s pour une piste stéréo" not in dialog.ac3_combo.toolTip()
        assert dialog.ac3_combo.toolTip().startswith("Débit demandé à l'encodeur AC-3")
        dialog.ac3_combo.setCurrentIndex(0)
        assert asked[1:] == [("ac3_bit_rate", Ac3BitRate.AUTO)]
        assert dialog.ac3_combo.toolTip().startswith("192 kb/s pour une piste stéréo")


class TestTheChecks:
    def test_a_choice_checks_the_disc_again(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        analysed_title: Callable[..., Title],
        reading: type[DialogReading],
    ) -> None:
        # the picture fitted to the disc gets what the sound leaves: more sound, less picture (a
        # sound that is converted: an AC-3 track that is copied keeps its own rate)
        for title in sample_project.titles:
            made = analysed_title(FILM, audio=(1,))
            assert made.media is not None
            made.media.audio[0] = AudioStreamInfo(index=1, codec="dts", channels=6, profile="DTS")
            title.source_path, title.media, title.audio_tracks = (
                made.source_path,
                made.media,
                made.audio_tracks,
            )
        sample_project.disc.video_quality = VideoQuality.FIT
        dialog = make_dialog()
        automatic = fitted_rate(reading, dialog)
        dialog.ac3_combo.setCurrentIndex(len(Ac3BitRate) - 1)  # 640 kb/s
        assert fitted_rate(reading, dialog) < automatic
        dialog.ac3_combo.setCurrentIndex(0)
        assert fitted_rate(reading, dialog) == automatic
        assert dialog.compile_button.isEnabled()


class TestWidths:
    @pytest.mark.parametrize("name", LANGUAGES)
    @pytest.mark.usefixtures("roomy_screen")
    def test_the_dialog_keeps_its_minimum_width(
        self, make_dialog: Callable[..., CompileDialog], language: None, name: str
    ) -> None:
        i18n.install(name)
        dialog = make_dialog()
        assert dialog.minimumSizeHint().width() <= dialog.minimumWidth() == MIN_WIDTH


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
        dialog.ac3_combo.setCurrentIndex(5)
        assert disc.ac3_bit_rate is Ac3BitRate.K384 and window.document.is_modified
        assert [stack.text(i) for i in range(stack.count())] == ["Débit AC-3"]
        dialog.reject()
        window.act_undo.trigger()
        assert disc.ac3_bit_rate is Ac3BitRate.AUTO and not window.document.is_modified
        reopened = window.compile_disc()  # it reads the project again
        assert reopened.ac3_combo.currentIndex() == 0
        reopened.reject()
        window.act_redo.trigger()
        again = window.compile_disc()
        assert again.ac3_combo.currentData() == "384"
        again.reject()

    def test_a_rate_that_is_chosen_again_is_no_step(self, window: MainWindow) -> None:
        stack = window.document.undo_stack
        dialog = window.compile_disc()
        dialog.ac3_combo.setCurrentIndex(2)
        dialog.ac3_combo.setCurrentIndex(2)  # nothing changes
        assert stack.count() == 1
        dialog.reject()

    def test_the_undo_step_is_in_the_language_of_the_interface(
        self, window: MainWindow, language: None
    ) -> None:
        i18n.install("en")
        dialog = window.compile_disc()
        dialog.ac3_combo.setCurrentIndex(2)
        assert window.document.undo_stack.undoText() == "AC-3 bit rate"
        dialog.reject()
