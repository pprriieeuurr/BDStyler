"""The video format of the disc in the "Compile disc" dialog: the list, the rates that follow it,
the note about a format that is not tried yet, what the checks say, and the undo step of the
windows (the legacy one and the modern one).

The same helpers as the frame rate (``test_compile_dialog_rate.py``): the dialog is only looked
at, never started, but for the lock of the list.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

from bdstyler import i18n
from bdstyler.core.disc_choices import VIDEO_FORMAT
from bdstyler.core.video_format import apply_video_format
from bdstyler.gui.compile_dialog import MIN_WIDTH, CompileDialog, DiscChoice, Phase
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    FrameRate,
    MenuResolution,
    Project,
    VideoFormat,
)

if TYPE_CHECKING:
    from conftest import DialogReading

# The sample project cites videos: they must exist to be assessed.
pytestmark = pytest.mark.usefixtures("sample_media")

LANGUAGES = ("fr", "en", "de", "es", "it")
RATES_1080 = ["23.976 i/s", "25 i/s", "29.97 i/s"]
RATES_720 = ["23.976 i/s", "50 i/s", "59.94 i/s"]


@pytest.fixture
def at_25(sample_project: Project) -> Project:
    """The sample project as a 1080 disc at 25 pictures a second."""
    sample_project.disc.frame_rate = FPS_25
    return sample_project


def pick(dialog: CompileDialog, video_format: VideoFormat) -> None:
    """Chooses ``video_format`` in the list, as a click on it does."""
    dialog.format_combo.setCurrentIndex(dialog.format_combo.findData(str(video_format.value)))


def settle(project: Project) -> Callable[[str, DiscChoice], None]:
    """What the window does for the dialog, without the window and its undo stack."""

    def ask(name: str, value: DiscChoice) -> None:
        if name == "video_format":
            assert isinstance(value, VideoFormat)
            apply_video_format(project, value)
        else:
            setattr(project.disc, name, value)

    return ask


class TestTheList:
    @pytest.mark.parametrize("video_format", list(VideoFormat), ids=lambda each: each.name)
    def test_it_offers_both_formats_and_starts_on_the_projects(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        video_format: VideoFormat,
    ) -> None:
        sample_project.disc.video_format = video_format
        combo = make_dialog().format_combo
        assert [combo.itemText(i) for i in range(combo.count())] == [
            "1080 (1920 × 1080)",
            "720p (1280 × 720), expérimental",
        ]
        assert [combo.itemData(i) for i in range(combo.count())] == ["1080", "720"]
        assert combo.currentData() == str(video_format.value)
        assert combo.toolTip() == VIDEO_FORMAT.option(video_format).tooltip

    def test_the_hint_of_720_says_it_is_experimental_and_what_it_cannot_do(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        combo = make_dialog().format_combo
        tip = combo.itemData(1, Qt.ItemDataRole.ToolTipRole)
        assert tip.startswith("Expérimental, essayé en partie sur une seule platine, à 50 i/s")
        assert (
            "Pas de 1080i natif" in tip and "copie sans ré-encodage n'accepte qu'une vidéo" in tip
        )

    def test_the_label_of_the_row_names_the_list(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        label = next(
            each for each in dialog.findChildren(QLabel) if each.text() == "Format vidéo :"
        )
        assert label.buddy() is dialog.format_choice
        assert dialog.format_choice.focusProxy() is dialog.format_combo

    def test_the_note_is_there_for_720_only(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        dialog = make_dialog()
        note = dialog.format_choice.note
        assert not note.isVisible()  # a 1080 disc has nothing to be warned of
        pick(dialog, VideoFormat.HD_720)
        assert note.isVisible() and note.text().startswith("Expérimental, essayé en partie")
        pick(dialog, VideoFormat.HD_1080)
        assert not note.isVisible()
        sample_project.disc.video_format = VideoFormat.HD_720
        assert make_dialog().format_choice.note.isVisible()  # a project that comes back as 720

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_note_and_the_row_are_in_the_language_of_the_interface(
        self, make_dialog: Callable[..., CompileDialog], language: None, name: str
    ) -> None:
        assert i18n.install(name) == name
        dialog = make_dialog()
        pick(dialog, VideoFormat.HD_720)
        row = next(
            each for each in dialog.findChildren(QLabel) if each.buddy() is dialog.format_choice
        )
        assert row.text().rstrip(" :") == i18n.tr("Format vidéo :").rstrip(" :")
        assert dialog.format_choice.note.text() == i18n.tr(
            "Expérimental, essayé en partie sur une seule platine, à 50 i/s. Films et menus en "
            "1280 × 720 progressif ; pas de 1080i natif, et la copie sans ré-encodage n'accepte "
            "qu'une vidéo déjà en 1280 × 720 progressif au rythme du disque."
        )
        if name != "fr":  # translated, not left in French
            assert "Expérimental" not in dialog.format_choice.note.text()
            assert row.text() != "Format vidéo :"


class TestChoosing:
    def test_a_choice_is_asked_of_the_window_once(
        self, make_dialog: Callable[..., CompileDialog], at_25: Project
    ) -> None:
        asked: list[tuple[str, DiscChoice]] = []
        ask = settle(at_25)

        def record(name: str, value: DiscChoice) -> None:
            asked.append((name, value))
            ask(name, value)

        dialog = make_dialog(set_disc_field=record)
        pick(dialog, VideoFormat.HD_720)
        assert asked == [("video_format", VideoFormat.HD_720)]  # the rate and the menus: its job
        dialog.format_choice.chosen.emit(VideoFormat.HD_720)  # the format in force: nothing asked
        assert asked == [("video_format", VideoFormat.HD_720)]
        pick(dialog, VideoFormat.HD_1080)
        assert asked[1:] == [("video_format", VideoFormat.HD_1080)]

    def test_without_a_window_the_project_is_converted_in_place(
        self, make_dialog: Callable[..., CompileDialog], at_25: Project
    ) -> None:
        dialog = make_dialog()  # nobody to make it an undo step: the project is changed directly
        pick(dialog, VideoFormat.HD_720)
        disc = at_25.disc
        assert (disc.video_format, disc.frame_rate) == (VideoFormat.HD_720, FPS_50)
        assert {menu.resolution for menu in at_25.menus} == {MenuResolution.HD_720}
        pick(dialog, VideoFormat.HD_1080)
        assert (disc.video_format, disc.frame_rate) == (VideoFormat.HD_1080, FPS_25)
        assert {menu.resolution for menu in at_25.menus} == {MenuResolution.HD_1080}

    def test_the_rates_follow_the_format(
        self,
        make_dialog: Callable[..., CompileDialog],
        at_25: Project,
        reading: type[DialogReading],
    ) -> None:
        dialog = make_dialog(set_disc_field=settle(at_25))
        combo = dialog.rate_combo
        assert reading.rates(dialog) == RATES_1080 and combo.currentText() == "25 i/s"
        pick(dialog, VideoFormat.HD_720)
        assert reading.rates(dialog) == RATES_720
        assert combo.currentText() == "50 i/s"  # 25 became 50, and the list shows it
        assert combo.currentData() == dialog.rate_choice.combo.currentData()
        pick(dialog, VideoFormat.HD_1080)
        assert reading.rates(dialog) == RATES_1080 and combo.currentText() == "25 i/s"

    @pytest.mark.parametrize(
        ("rate", "on_720"),
        [
            (FPS_23_976, FPS_23_976),  # on both: kept
            (FPS_25, FPS_50),
            (FPS_29_97, FPS_59_94),
        ],
        ids=lambda rate: rate.label,
    )
    def test_the_rate_shown_is_the_one_the_project_holds(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        rate: FrameRate,
        on_720: FrameRate,
    ) -> None:
        sample_project.disc.frame_rate = rate
        dialog = make_dialog(set_disc_field=settle(sample_project))
        pick(dialog, VideoFormat.HD_720)
        assert sample_project.disc.frame_rate == on_720
        assert dialog.rate_combo.currentData() == dialog.rate_choice.combo.currentData()
        assert dialog.rate_combo.currentText() == f"{on_720.label} i/s"
        assert dialog.rate_combo.itemText(0) != f"{rate.label} i/s (non prise en charge)"

    def test_choosing_a_rate_after_the_format_goes_into_the_project(
        self, make_dialog: Callable[..., CompileDialog], at_25: Project
    ) -> None:
        dialog = make_dialog(set_disc_field=settle(at_25))
        pick(dialog, VideoFormat.HD_720)
        dialog.rate_combo.setCurrentIndex(2)
        assert at_25.disc.frame_rate == FPS_59_94 and at_25.disc.video_format is VideoFormat.HD_720

    def test_the_checks_are_made_again(
        self,
        make_dialog: Callable[..., CompileDialog],
        at_25: Project,
        reading: type[DialogReading],
    ) -> None:
        dialog = make_dialog(set_disc_field=settle(at_25))
        assert any("1080i" in line for line in reading.lines(dialog))  # 25 i/s: a 1080i disc
        pick(dialog, VideoFormat.HD_720)
        assert not any("1080i" in line for line in reading.lines(dialog))  # 50 i/s: progressive
        assert dialog.compile_button.isEnabled()
        pick(dialog, VideoFormat.HD_1080)
        assert any("1080i" in line for line in reading.lines(dialog))

    def test_the_list_is_locked_from_the_start_of_the_compilation(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        writers: SimpleNamespace,
    ) -> None:
        dialog = make_dialog(writer=writers.empty_disc())
        assert dialog.format_choice.isEnabled() and dialog.format_combo.isEnabled()
        assert dialog.start()
        assert not dialog.format_combo.isEnabled() and not dialog.format_choice.isEnabled()
        assert dialog.wait() and dialog.phase is Phase.FINISHED
        assert not dialog.format_combo.isEnabled()


class TestWhatTheDialogSays:
    def test_a_rate_that_a_720_disc_cannot_have_is_shown_and_refused(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        reading: type[DialogReading],
    ) -> None:
        apply_video_format(sample_project, VideoFormat.HD_720)
        sample_project.disc.frame_rate = FPS_25  # a file written by hand
        dialog = make_dialog()
        assert reading.rates(dialog) == ["25 i/s (non prise en charge)", *RATES_720]
        assert dialog.rate_combo.currentIndex() == 0  # what the project holds, not a blank
        assert any(
            line.startswith("✗")
            and "Cadence de 25 i/s non prise en charge (23.976, 50 ou 59.94 seulement)" in line
            for line in reading.lines(dialog)
        )  # the refusal is the writer's
        assert not dialog.compile_button.isEnabled()

    def test_the_checks_say_that_720p_is_experimental_and_only_then(
        self,
        make_dialog: Callable[..., CompileDialog],
        at_25: Project,
        reading: type[DialogReading],
    ) -> None:
        def said(dialog: CompileDialog) -> list[str]:
            return [line for line in reading.lines(dialog) if line.startswith("⚠  Disque 720p")]

        dialog = make_dialog(set_disc_field=settle(at_25))
        assert said(dialog) == []
        pick(dialog, VideoFormat.HD_720)
        (line,) = said(dialog)
        assert "expérimental, essayé en partie sur une seule platine" in line
        assert dialog.compile_button.isEnabled()  # a warning: the user is told, not stopped
        pick(dialog, VideoFormat.HD_1080)
        assert said(dialog) == []

    def test_the_suggestion_for_25_i_s_videos_is_50_on_a_720_disc(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_videos: Callable[..., Project],
        reading: type[DialogReading],
    ) -> None:
        project = with_videos((FPS_25, 60_000))
        dialog = make_dialog(project, set_disc_field=settle(project))
        assert reading.suggested(dialog) == (
            "Suggestion pour vos vidéos : 25 i/s | Utiliser 25 i/s"
        )
        pick(dialog, VideoFormat.HD_720)
        assert reading.suggested(dialog) == "Suggestion pour vos vidéos : 50 i/s | Utiliser 50 i/s"
        dialog.rate_choice.suggestion_button.click()
        assert project.disc.frame_rate == FPS_50 and reading.suggested(dialog) is None
        pick(dialog, VideoFormat.HD_1080)  # the rate that the format gave: 25, the video's
        assert project.disc.frame_rate == FPS_25 and reading.suggested(dialog) is None

    def test_a_video_at_the_rate_of_a_720_disc_is_not_converted(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_videos: Callable[..., Project],
        reading: type[DialogReading],
    ) -> None:
        project = with_videos((FPS_50, 60_000), disc=FPS_50)
        apply_video_format(project, VideoFormat.HD_720)
        dialog = make_dialog(project)
        assert reading.conversions(dialog) == 0 and reading.suggested(dialog) is None


class TestTheWidth:
    @pytest.mark.parametrize("name", LANGUAGES)
    @pytest.mark.usefixtures("roomy_screen")
    def test_the_dialog_keeps_its_minimum_width_with_the_note_shown(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_videos: Callable[..., Project],
        language: None,
        name: str,
    ) -> None:
        i18n.install(name)
        project = with_videos((FPS_29_97, 60_000), disc=FPS_25)
        dialog = make_dialog(project, set_disc_field=settle(project))
        pick(
            dialog, VideoFormat.HD_720
        )  # the note, a suggestion: the rows have their longest texts
        assert dialog.format_choice.note.isVisible()
        assert dialog.minimumSizeHint().width() <= dialog.minimumWidth() == MIN_WIDTH

    @pytest.mark.parametrize("name", LANGUAGES)
    @pytest.mark.parametrize("already", [VideoFormat.HD_1080, VideoFormat.HD_720])
    def test_the_note_is_never_cut_in_half(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        language: None,
        name: str,
        already: VideoFormat,
    ) -> None:
        # on a screen that is not high (the window is made no higher than its layouts ask for)
        i18n.install(name)
        sample_project.disc.video_format = already
        dialog = make_dialog(set_disc_field=settle(sample_project))
        pick(dialog, VideoFormat.HD_720)
        for _ in range(3):  # the layouts ask again as the label learns its width
            dialog.resize(dialog.minimumWidth(), 1)  # as short as the window can be
            QApplication.processEvents()
        note = dialog.format_choice.note
        assert note.isVisible() and note.height() >= note.heightForWidth(note.width())


class TestMainWindow:
    @pytest.fixture
    def window(
        self,
        qapp: QApplication,
        with_videos: Callable[..., Project],
        tmp_path: Path,
        writers: SimpleNamespace,
    ) -> MainWindow:
        project = with_videos((FPS_25, 60_000), disc=FPS_25)
        win = MainWindow(ProjectDocument(project, tmp_path / "demo.bdstyler"), restore_state=False)
        win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        win.disc_writer = writers.refusing
        win.show()
        qapp.processEvents()
        return win

    @staticmethod
    def sizes(window: MainWindow) -> tuple[VideoFormat, str, list[str]]:
        """What the project and the open menu say: the format, the rate, the sizes of the menus."""
        project = window.document.project
        scene = window.current_scene()
        assert scene is not None
        rect = scene.sceneRect()
        return (
            project.disc.video_format,
            project.disc.frame_rate.label,
            [f"{menu.size[0]}x{menu.size[1]}" for menu in project.menus]
            + [f"{rect.width():.0f}x{rect.height():.0f}"],
        )

    def test_the_format_is_one_step_that_can_be_undone_and_redone(
        self, window: MainWindow, reading: type[DialogReading]
    ) -> None:
        stack = window.document.undo_stack
        assert self.sizes(window) == (VideoFormat.HD_1080, "25", ["1920x1080"] * 2 + ["1920x1080"])
        dialog = window.compile_disc()
        pick(dialog, VideoFormat.HD_720)
        assert self.sizes(window) == (VideoFormat.HD_720, "50", ["1280x720"] * 2 + ["1280x720"])
        assert [stack.text(i) for i in range(stack.count())] == ["Format vidéo"]  # not four
        assert window.document.is_modified
        assert "Disque en 1280 × 720, 2 menus convertis, cadence 50 i/s" in (
            window.statusBar().currentMessage()
        )
        assert reading.rates(dialog) == RATES_720
        dialog.reject()

        window.act_undo.trigger()  # the menu on screen, the project, everything
        assert self.sizes(window) == (VideoFormat.HD_1080, "25", ["1920x1080"] * 2 + ["1920x1080"])
        assert not window.document.is_modified
        reopened = window.compile_disc()  # the dialog reads the project again
        assert (
            reopened.format_combo.currentData() == "1080"
            and not reopened.format_choice.note.isVisible()
        )
        assert (
            reading.rates(reopened) == RATES_1080 and reopened.rate_combo.currentText() == "25 i/s"
        )
        reopened.reject()

        window.act_redo.trigger()
        assert self.sizes(window) == (VideoFormat.HD_720, "50", ["1280x720"] * 2 + ["1280x720"])
        again = window.compile_disc()
        assert again.format_combo.currentData() == "720" and again.format_choice.note.isVisible()
        assert reading.rates(again) == RATES_720 and again.rate_combo.currentText() == "50 i/s"
        again.reject()

    def test_going_back_to_1080_is_one_step_too(self, window: MainWindow) -> None:
        stack = window.document.undo_stack
        dialog = window.compile_disc()
        pick(dialog, VideoFormat.HD_720)
        pick(dialog, VideoFormat.HD_1080)
        assert stack.count() == 2 and self.sizes(window)[:2] == (VideoFormat.HD_1080, "25")
        dialog.reject()
        window.act_undo.trigger()
        assert self.sizes(window)[:2] == (VideoFormat.HD_720, "50")
        window.act_undo.trigger()
        assert self.sizes(window)[:2] == (VideoFormat.HD_1080, "25")

    def test_the_step_and_the_message_are_in_the_language_of_the_interface(
        self, window: MainWindow, language: None
    ) -> None:
        i18n.install("en")
        dialog = window.compile_disc()
        pick(dialog, VideoFormat.HD_720)
        assert window.document.undo_stack.undoText() == "Video format"
        assert window.statusBar().currentMessage() == (
            "Disc at 1280 × 720, 2 menus converted, frame rate 50 fps."
        )
        dialog.reject()

    def test_the_modern_window_does_the_same(
        self,
        qapp: QApplication,
        with_videos: Callable[..., Project],
        tmp_path: Path,
        writers: SimpleNamespace,
        reading: type[DialogReading],
    ) -> None:
        project = with_videos((FPS_25, 60_000), disc=FPS_25)
        win = ModernWindow(
            ProjectDocument(project, tmp_path / "demo.bdstyler"), restore_state=False
        )
        win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        win.disc_writer = writers.refusing
        win.show()
        qapp.processEvents()
        dialog = win.compile_disc()
        pick(dialog, VideoFormat.HD_720)
        assert win.document.undo_stack.count() == 1
        assert {menu.resolution for menu in project.menus} == {MenuResolution.HD_720}
        assert reading.rates(dialog) == RATES_720
        dialog.reject()
        win.act_undo.trigger()
        assert (
            project.disc.video_format is VideoFormat.HD_1080 and project.disc.frame_rate == FPS_25
        )
        assert {menu.resolution for menu in project.menus} == {MenuResolution.HD_1080}
        again = win.compile_disc()
        assert reading.rates(again) == RATES_1080 and again.rate_combo.currentText() == "25 i/s"
        again.reject()
