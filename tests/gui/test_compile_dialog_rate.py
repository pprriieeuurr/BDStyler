"""The frame rate of the disc in the "Compile disc" dialog: the list, what it suggests for the
videos of the project, a rate that a disc cannot have, and the undo steps of the main window.

The writer is the real one for what it refuses and for the sizes (no encoding happens here: the
dialog is only looked at, never started); the rest of the dialog is tested in
``test_compile_dialog.py``.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QStandardItemModel
from PySide6.QtWidgets import QApplication, QLabel

from bdstyler import i18n
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.disc_choices import DISC_RATES, FRAME_RATE
from bdstyler.core.video_choices import deinterlace_option
from bdstyler.gui.compile_dialog import CompileDialog, DiscChoice, Phase
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Deinterlace,
    FrameRate,
    Project,
    Title,
)
from bdstyler.tasks import CancelCheck, ProgressCallback

# The sample project cites videos: they must exist to be assessed.
pytestmark = pytest.mark.usefixtures("sample_media")

#: The checks that say a video is converted to the rate of the disc, whatever the sentence.
CONVERSION = "title.frame_rate_"


class Writer(BdmvkitWriter):
    """What the real writer refuses and counts, without the tools it needs to write."""

    def missing_requirements(self) -> list[str]:
        return []


class Writing(Writer):
    """The same, and an empty disc folder when it is asked to write."""

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        (out_dir / "BDMV").mkdir(parents=True)
        return WriteResult(disc_dir=out_dir, clips=())


@pytest.fixture
def make_dialog(
    qapp: QApplication, sample_project: Project, tmp_path: Path
) -> Callable[..., CompileDialog]:
    def make(
        project: Project | None = None,
        set_disc_field: Callable[[str, DiscChoice], None] | None = None,
        writer: Writer | None = None,
    ) -> CompileDialog:
        dialog = CompileDialog(
            project or sample_project,
            base_dir=tmp_path,
            writer=writer or Writer(),
            iso_backend=None,
            set_disc_field=set_disc_field,
        )
        dialog.show()
        return dialog

    return make


@pytest.fixture
def with_videos(
    sample_project: Project, analysed_title: Callable[..., Title]
) -> Callable[..., Project]:
    """``with_videos(*(rate, length in ms))``: the sample project with a video analysed at each
    of these rates; the disc is at 23.976, or at ``disc=``.
    """

    def make(*videos: tuple[FrameRate, int], disc: FrameRate = FPS_23_976) -> Project:
        for rate, length in videos:
            sample_project.add_title(analysed_title(length, frame_rate=rate))
        sample_project.disc.frame_rate = disc
        return sample_project

    return make


def conversions(dialog: CompileDialog) -> int:
    """How many of the warnings of the plan announce a video converted to the rate of the disc."""
    plan = dialog._assessment.plan
    assert plan is not None
    return sum(issue.code.startswith(CONVERSION) for issue in plan.warnings)


def lines(dialog: CompileDialog) -> list[str]:
    return [dialog.checks_list.item(row).text() for row in range(dialog.checks_list.count())]


def suggested(dialog: CompileDialog) -> str | None:
    """What the suggestion says (its sentence and its button), ``None`` when it is not shown."""
    choice = dialog.rate_choice
    if not choice.suggestion.isVisible():
        return None
    return f"{choice.suggestion_label.text()} | {choice.suggestion_button.text()}"


class TestTheList:
    @pytest.mark.parametrize("rate", DISC_RATES, ids=lambda rate: rate.label)
    def test_it_offers_the_rates_of_a_disc_and_starts_on_the_projects(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project, rate: FrameRate
    ) -> None:
        sample_project.disc.frame_rate = rate
        combo = make_dialog().rate_combo
        assert [combo.itemText(i) for i in range(combo.count())] == [
            "23.976 i/s",
            "25 i/s",
            "29.97 i/s",
        ]
        assert combo.currentIndex() == DISC_RATES.index(rate)
        assert combo.toolTip() == FRAME_RATE.option(rate).tooltip  # the closed list says it too

    def test_the_label_of_the_row_names_the_list(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        label = next(  # "Cadence :" and its accelerator, as the keyboard user reaches the list
            each for each in dialog.findChildren(QLabel) if each.text() == "Cadence :"
        )
        assert label.buddy() is dialog.rate_choice
        assert dialog.rate_choice.focusProxy() is dialog.rate_combo

    def test_a_choice_goes_into_the_project_once(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        asked: list[tuple[str, DiscChoice]] = []

        def ask(name: str, value: DiscChoice) -> None:
            asked.append((name, value))
            setattr(sample_project.disc, name, value)

        dialog = make_dialog(set_disc_field=ask)
        dialog.rate_combo.setCurrentIndex(1)
        assert asked == [("frame_rate", FPS_25)] and sample_project.disc.frame_rate == FPS_25
        assert dialog.rate_combo.toolTip().startswith("Télévision européenne")
        dialog.rate_choice.chosen.emit(FPS_25)  # the rate in force: nothing is asked again
        dialog.rate_combo.setCurrentIndex(2)
        assert asked[1:] == [("frame_rate", FPS_29_97)]

    def test_a_choice_checks_the_disc_again(
        self, make_dialog: Callable[..., CompileDialog], with_videos: Callable[..., Project]
    ) -> None:
        dialog = make_dialog(with_videos((FPS_25, 60_000)))
        assert conversions(dialog) == 1  # 25 i/s on a disc at 23.976
        dialog.rate_combo.setCurrentIndex(1)  # 25 i/s: this video is at the rate of the disc
        assert conversions(dialog) == 0
        dialog.rate_combo.setCurrentIndex(2)
        assert conversions(dialog) == 1
        assert dialog.compile_button.isEnabled()


class TestTheNameOfTheRow:
    @pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it"])
    def test_the_hint_of_the_fields_names_the_row_that_the_dialog_shows(
        self, make_dialog: Callable[..., CompileDialog], language: None, name: str
    ) -> None:
        # "Frame rate" in the hint, and in the guides, is the row the user looks for
        assert i18n.install(name) == name
        dialog = make_dialog()
        label = next(
            each for each in dialog.findChildren(QLabel) if each.buddy() is dialog.rate_choice
        )
        row = label.text().replace("&", "").rstrip(" :")
        hint = deinterlace_option(Deinterlace.FIELDS).tooltip
        assert re.search(rf"[«“„] ?{re.escape(row)} ?[»”“]", hint), (row, name)


class TestTheDiscThatIs1080i:
    """The checks of the dialog say that a disc at 25 or 29.97 is 1080i and not tried yet."""

    @staticmethod
    def declared(dialog: CompileDialog) -> list[str]:
        return [line for line in lines(dialog) if "1080i" in line]

    def test_the_checks_say_it_for_a_rate_that_has_fields_and_only_then(
        self, make_dialog: Callable[..., CompileDialog], with_videos: Callable[..., Project]
    ) -> None:
        dialog = make_dialog(with_videos((FPS_25, 60_000)))
        assert self.declared(dialog) == []  # 23.976
        dialog.rate_combo.setCurrentIndex(1)  # 25 i/s
        (line,) = self.declared(dialog)
        assert "Disque à 25 i/s" in line and "non essayé sur une platine" in line
        dialog.rate_combo.setCurrentIndex(2)  # 29.97 i/s
        (line,) = self.declared(dialog)
        assert "Disque à 29.97 i/s" in line
        dialog.rate_combo.setCurrentIndex(0)
        assert self.declared(dialog) == []

    def test_it_is_a_warning_that_does_not_stop_the_compilation(
        self, make_dialog: Callable[..., CompileDialog], with_videos: Callable[..., Project]
    ) -> None:
        dialog = make_dialog(with_videos((FPS_25, 60_000), disc=FPS_25))
        assert self.declared(dialog) and dialog.compile_button.isEnabled()


class TestTheSuggestion:
    @pytest.mark.parametrize(
        ("video", "expected"),
        [
            (FPS_25, "25 i/s"),
            (FPS_50, "25 i/s"),  # twice the rate of the disc: one picture in two
            (FPS_29_97, "29.97 i/s"),
            (FPS_59_94, "29.97 i/s"),
            (FrameRate(60), "29.97 i/s"),
            (FrameRate(100), "25 i/s"),  # halved again, not once
            (FPS_23_976, None),  # the rate of the disc already
            (FPS_24, None),  # which is what a disc at 23.976 does with it
        ],
        ids=lambda value: str(value.label if isinstance(value, FrameRate) else value),
    )
    def test_it_says_what_suits_the_videos_when_that_is_not_the_rate_chosen(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_videos: Callable[..., Project],
        video: FrameRate,
        expected: str | None,
    ) -> None:
        dialog = make_dialog(with_videos((video, 60_000)))
        assert suggested(dialog) == (
            None
            if expected is None
            else f"Suggestion pour vos vidéos : {expected} | Utiliser {expected}"
        )

    def test_it_is_silent_when_no_video_says_its_rate(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()  # the titles of the sample project are not analysed
        assert suggested(dialog) is None and not dialog.rate_choice.suggestion_button.isVisible()

    def test_the_rate_of_most_of_the_length_is_the_one_suggested(
        self, make_dialog: Callable[..., CompileDialog], with_videos: Callable[..., Project]
    ) -> None:
        dialog = make_dialog(with_videos((FPS_25, 120_000), (FPS_29_97, 600_000)))
        assert suggested(dialog) == "Suggestion pour vos vidéos : 29.97 i/s | Utiliser 29.97 i/s"

    def test_it_is_said_in_the_language_of_the_interface(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_videos: Callable[..., Project],
        language: None,
    ) -> None:
        i18n.install("en")
        dialog = make_dialog(with_videos((FPS_50, 60_000)))
        assert suggested(dialog) == "Suggestion for your videos: 25 fps | Use 25 fps"
        assert dialog.rate_choice.suggestion_button.toolTip().startswith("The frame rate closest")

    def test_the_button_takes_it_and_the_suggestion_follows_the_rate(
        self, make_dialog: Callable[..., CompileDialog], with_videos: Callable[..., Project]
    ) -> None:
        project = with_videos((FPS_29_97, 60_000))
        dialog = make_dialog(project)
        assert conversions(dialog) == 1
        dialog.rate_choice.suggestion_button.click()
        assert project.disc.frame_rate == FPS_29_97 and dialog.rate_combo.currentIndex() == 2
        assert conversions(dialog) == 0 and suggested(dialog) is None  # nothing to suggest now
        dialog.rate_combo.setCurrentIndex(1)  # the user chooses another: it comes back
        assert suggested(dialog) == "Suggestion pour vos vidéos : 29.97 i/s | Utiliser 29.97 i/s"
        dialog.rate_combo.setCurrentIndex(2)
        assert suggested(dialog) is None

    def test_the_rate_and_the_suggestion_are_locked_from_the_start_of_the_compilation(
        self, make_dialog: Callable[..., CompileDialog], with_videos: Callable[..., Project]
    ) -> None:
        dialog = make_dialog(with_videos((FPS_50, 60_000)), writer=Writing())
        choice = dialog.rate_choice
        assert suggested(dialog) is not None and dialog.phase is Phase.SETUP
        assert choice.combo.isEnabled() and choice.suggestion_button.isEnabled()
        assert dialog.start()
        assert not choice.combo.isEnabled() and not choice.suggestion_button.isEnabled()
        assert dialog.wait() and dialog.phase is Phase.FINISHED
        assert not choice.combo.isEnabled() and not choice.suggestion_button.isEnabled()


class TestARateThatADiscCannotHave:
    def test_it_is_shown_refused_and_never_chosen_again(
        self, make_dialog: Callable[..., CompileDialog], with_videos: Callable[..., Project]
    ) -> None:
        project = with_videos((FPS_24, 60_000), disc=FPS_24)  # a file written by hand
        dialog = make_dialog(project)
        combo = dialog.rate_combo
        assert [combo.itemText(i) for i in range(combo.count())] == [
            "24 i/s (non prise en charge)",
            "23.976 i/s",
            "25 i/s",
            "29.97 i/s",
        ]
        assert combo.currentIndex() == 0  # what the project holds, not a blank
        tip = combo.itemData(0, Qt.ItemDataRole.ToolTipRole)
        assert tip.startswith("BDStyler n'écrit pas de disque")  # why it is not offered
        model = combo.model()
        assert isinstance(model, QStandardItemModel)
        item = model.item(0)
        assert item is not None and not item.isEnabled()  # shown, not offered
        assert any(
            line.startswith("✗") and "24 i/s non prise en charge" in line for line in lines(dialog)
        )  # the refusal is the writer's
        assert not dialog.compile_button.isEnabled()
        assert suggested(dialog) == "Suggestion pour vos vidéos : 23.976 i/s | Utiliser 23.976 i/s"

        dialog.rate_choice.suggestion_button.click()
        assert project.disc.frame_rate == FPS_23_976 and combo.currentIndex() == 1
        assert not any("non prise en charge" in line for line in lines(dialog))
        assert dialog.compile_button.isEnabled()

    @pytest.mark.parametrize("rate", [FPS_50, FPS_59_94, FrameRate(30)], ids=lambda r: r.label)
    def test_whatever_the_unsupported_rate_the_list_shows_it(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project, rate: FrameRate
    ) -> None:
        sample_project.disc.frame_rate = rate
        combo = make_dialog().rate_combo
        assert combo.count() == 4 and combo.currentIndex() == 0
        assert combo.currentText().endswith("(non prise en charge)")


class TestWidths:
    @pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it"])
    def test_the_dialog_keeps_its_minimum_width_with_the_longest_texts(
        self,
        make_dialog: Callable[..., CompileDialog],
        with_videos: Callable[..., Project],
        language: None,
        name: str,
    ) -> None:
        i18n.install(name)
        # an unsupported rate and a suggestion: the row has its longest texts
        dialog = make_dialog(with_videos((FPS_29_97, 60_000), disc=FPS_24))
        assert suggested(dialog) is not None
        assert dialog.minimumSizeHint().width() <= dialog.minimumWidth() == 720

    @pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it"])
    def test_no_rate_is_wider_than_the_names_of_the_qualities(
        self,
        make_dialog: Callable[..., CompileDialog],
        language: None,
        name: str,
    ) -> None:
        i18n.install(name)
        dialog = make_dialog()
        metrics = QFontMetrics(dialog.rate_combo.font())

        def widest(combo_texts: list[str]) -> int:
            return max(metrics.horizontalAdvance(text) for text in combo_texts)

        rates = [dialog.rate_combo.itemText(i) for i in range(dialog.rate_combo.count())]
        qualities = [dialog.quality_combo.itemText(i) for i in range(dialog.quality_combo.count())]
        assert widest(rates) <= widest(qualities)


class TestMainWindow:
    @pytest.fixture
    def window(
        self, qapp: QApplication, with_videos: Callable[..., Project], tmp_path: Path
    ) -> MainWindow:
        project = with_videos((FPS_50, 60_000))
        win = MainWindow(ProjectDocument(project, tmp_path / "demo.bdstyler"), restore_state=False)
        win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        win.disc_writer = Writer
        win.show()
        qapp.processEvents()
        return win

    def test_a_choice_is_one_step_that_can_be_undone_and_redone(self, window: MainWindow) -> None:
        disc, stack = window.document.project.disc, window.document.undo_stack
        dialog = window.compile_disc()
        dialog.rate_combo.setCurrentIndex(1)
        assert disc.frame_rate == FPS_25 and window.document.is_modified
        assert [stack.text(i) for i in range(stack.count())] == ["Cadence du disque"]
        dialog.reject()
        window.act_undo.trigger()
        assert disc.frame_rate == FPS_23_976 and not window.document.is_modified
        reopened = window.compile_disc()  # it reads the project again
        assert reopened.rate_combo.currentIndex() == 0
        assert suggested(reopened) is not None  # 25 i/s suits the video again
        reopened.reject()
        window.act_redo.trigger()
        again = window.compile_disc()
        assert again.rate_combo.currentIndex() == 1 and suggested(again) is None
        again.reject()

    def test_the_button_of_the_suggestion_is_one_step_too(self, window: MainWindow) -> None:
        stack = window.document.undo_stack
        dialog = window.compile_disc()
        dialog.rate_choice.suggestion_button.click()
        assert window.document.project.disc.frame_rate == FPS_25
        assert stack.count() == 1 and stack.undoText() == "Cadence du disque"
        dialog.reject()

    def test_the_undo_step_is_in_the_language_of_the_interface(
        self, window: MainWindow, language: None
    ) -> None:
        i18n.install("en")
        dialog = window.compile_disc()
        dialog.rate_combo.setCurrentIndex(2)
        assert window.document.undo_stack.undoText() == "Disc frame rate"
        dialog.reject()
